"""Asking Claude to split the tables. The API is always faked here."""

import json
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import anthropic
import httpx

from app.core.config import settings
from app.services import waiter_split_ai
from app.services.waiter_split import SplitTable

TABLES = [
    SplitTable("t0", "Table 1", "indoor", 0.0, 0.0, 2),
    SplitTable("t1", "Table 2", "indoor", 1.0, 0.0, 4),
    SplitTable("t2", "Table 3", "terrace", 5.0, 0.0, 4),
]
SERVERS = ["staff-a", "staff-b"]


def _reply(assignments, stop_reason="end_turn"):
    text = json.dumps({"assignments": assignments})
    return SimpleNamespace(
        stop_reason=stop_reason,
        content=[SimpleNamespace(type="text", text=text)],
    )


def _fake_client(response=None, error=None):
    client = MagicMock()
    if error is not None:
        client.messages.create.side_effect = error
    else:
        client.messages.create.return_value = response
    return client


def test_returns_checked_split_from_structured_answer(monkeypatch):
    monkeypatch.setattr(settings, "ANTHROPIC_API_KEY", "test-key")
    client = _fake_client(
        _reply(
            [
                {"table_id": "t0", "staff_id": "staff-a"},
                {"table_id": "t1", "staff_id": "staff-a"},
            ]
        )
    )
    with patch.object(waiter_split_ai.anthropic, "Anthropic", return_value=client):
        split = waiter_split_ai.ask_claude_for_split(TABLES, SERVERS, {"t2": "staff-b"})

    assert split == {"t0": "staff-a", "t1": "staff-a"}
    kwargs = client.messages.create.call_args.kwargs
    assert kwargs["model"] == settings.WAITER_ASSIGN_MODEL
    assert kwargs["output_config"]["format"]["type"] == "json_schema"
    sent = json.dumps(kwargs["messages"]) + json.dumps(kwargs.get("system", ""))
    assert "staff-a" in sent and "Table 1" in sent


def test_repeated_table_returns_none(monkeypatch):
    monkeypatch.setattr(settings, "ANTHROPIC_API_KEY", "test-key")
    client = _fake_client(
        _reply(
            [
                {"table_id": "t0", "staff_id": "staff-a"},
                {"table_id": "t0", "staff_id": "staff-b"},
                {"table_id": "t1", "staff_id": "staff-a"},
                {"table_id": "t2", "staff_id": "staff-b"},
            ]
        )
    )
    with patch.object(waiter_split_ai.anthropic, "Anthropic", return_value=client):
        assert waiter_split_ai.ask_claude_for_split(TABLES, SERVERS, {}) is None


def test_invalid_answer_returns_none(monkeypatch):
    monkeypatch.setattr(settings, "ANTHROPIC_API_KEY", "test-key")
    client = _fake_client(_reply([{"table_id": "t0", "staff_id": "nobody"}]))
    with patch.object(waiter_split_ai.anthropic, "Anthropic", return_value=client):
        assert waiter_split_ai.ask_claude_for_split(TABLES, SERVERS, {}) is None


def test_refusal_returns_none(monkeypatch):
    monkeypatch.setattr(settings, "ANTHROPIC_API_KEY", "test-key")
    client = _fake_client(_reply([], stop_reason="refusal"))
    with patch.object(waiter_split_ai.anthropic, "Anthropic", return_value=client):
        assert waiter_split_ai.ask_claude_for_split(TABLES, SERVERS, {}) is None


def test_api_error_returns_none(monkeypatch):
    monkeypatch.setattr(settings, "ANTHROPIC_API_KEY", "test-key")
    request = httpx.Request("POST", "https://api.anthropic.com/v1/messages")
    client = _fake_client(error=anthropic.APITimeoutError(request=request))
    with patch.object(waiter_split_ai.anthropic, "Anthropic", return_value=client):
        assert waiter_split_ai.ask_claude_for_split(TABLES, SERVERS, {}) is None


def test_no_key_returns_none_without_calling(monkeypatch):
    monkeypatch.setattr(settings, "ANTHROPIC_API_KEY", "")
    factory = MagicMock()
    with patch.object(waiter_split_ai.anthropic, "Anthropic", factory):
        assert waiter_split_ai.ask_claude_for_split(TABLES, SERVERS, {}) is None
    factory.assert_not_called()


def test_unexpected_error_returns_none(monkeypatch):
    monkeypatch.setattr(settings, "ANTHROPIC_API_KEY", "test-key")
    client = _fake_client(error=TypeError("unexpected keyword 'output_config'"))
    with patch.object(waiter_split_ai.anthropic, "Anthropic", return_value=client):
        assert waiter_split_ai.ask_claude_for_split(TABLES, SERVERS, {}) is None
