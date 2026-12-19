"""Asking Claude how to split a service's tables among the waiters on shift.

One request with a JSON-schema answer. Anything short of a split that passes
`check_split` (no key, an API error or timeout, a refusal, bad JSON, a table
missing or repeated, an unknown waiter) gives None, and the caller falls back
to the fixed rule: the host board never goes without a split because of the AI.

Only table data and opaque staff ids are sent, never anyone's name.
"""

import json
import logging

import anthropic

from app.core.config import settings
from app.services.waiter_split import SplitTable, check_split

logger = logging.getLogger(__name__)

TIMEOUT_SECONDS = 20.0
MAX_TOKENS = 4000

SYSTEM_PROMPT = """You split a restaurant's tables among the waiters working one service.

Rules, in order of importance:
1. Every table in "tables" goes to exactly one waiter id from "waiters".
2. Each waiter gets a group of tables that sit close together on the floor plan (x, y). Tables with no position can go anywhere.
3. Keep a zone with a single waiter when the seats allow it.
4. Balance the seats each waiter serves. The "fixed" tables already belong to a waiter: do not list them, but count their seats in that waiter's load.

Answer only with the JSON object the schema asks for."""

ANSWER_SCHEMA = {
    "type": "object",
    "properties": {
        "assignments": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "table_id": {"type": "string"},
                    "staff_id": {"type": "string"},
                },
                "required": ["table_id", "staff_id"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["assignments"],
    "additionalProperties": False,
}


def _request_body(
    tables: list[SplitTable], server_ids: list[str], fixed: dict[str, str]
) -> str:
    seats = {t.id: t.seats for t in tables}
    return json.dumps(
        {
            "tables": [
                {
                    "id": t.id,
                    "name": t.name,
                    "zone": t.zone,
                    "x": t.x,
                    "y": t.y,
                    "seats": t.seats,
                }
                for t in tables
                if t.id not in fixed
            ],
            "waiters": sorted(server_ids),
            "fixed": [
                {
                    "table_id": table_id,
                    "staff_id": staff_id,
                    "seats": seats.get(table_id, 0),
                }
                for table_id, staff_id in sorted(fixed.items())
            ],
        },
        sort_keys=True,
    )


def _parse_answer(response) -> dict[str, str] | None:
    if getattr(response, "stop_reason", None) != "end_turn":
        return None
    text = next((b.text for b in response.content if b.type == "text"), None)
    if text is None:
        return None
    try:
        rows = json.loads(text)["assignments"]
        split: dict[str, str] = {}
        for row in rows:
            table_id, staff_id = str(row["table_id"]), str(row["staff_id"])
            if table_id in split:
                return None
            split[table_id] = staff_id
    except (ValueError, KeyError, TypeError):
        return None
    return split


def ask_claude_for_split(
    tables: list[SplitTable], server_ids: list[str], fixed: dict[str, str]
) -> dict[str, str] | None:
    """A checked table -> waiter split from Claude, or None to use the rule."""
    if not settings.ANTHROPIC_API_KEY or not server_ids:
        return None
    try:
        client = anthropic.Anthropic(
            api_key=settings.ANTHROPIC_API_KEY,
            timeout=TIMEOUT_SECONDS,
            max_retries=0,
        )
        response = client.messages.create(
            model=settings.WAITER_ASSIGN_MODEL,
            max_tokens=MAX_TOKENS,
            system=SYSTEM_PROMPT,
            messages=[
                {"role": "user", "content": _request_body(tables, server_ids, fixed)}
            ],
            output_config={"format": {"type": "json_schema", "schema": ANSWER_SCHEMA}},
        )
    except Exception as exc:  # noqa: BLE001 - any failure means "use the rule"
        # Only the type: an SDK error message can carry request details.
        logger.warning("Waiter split: Claude unavailable (%s)", type(exc).__name__)
        return None

    split = _parse_answer(response)
    if split is None:
        logger.warning("Waiter split: unusable answer from Claude")
        return None
    checked = check_split(split, tables, server_ids, fixed)
    if checked is None:
        logger.warning("Waiter split: Claude's split failed the check")
    return checked
