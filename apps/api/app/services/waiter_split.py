"""Splitting a service's tables among the waiters on shift.

Two pure pieces, no database: the fixed rule the app falls back to when Claude
gives no usable answer, and the check every split must pass before it is
written. "Fixed" tables are the ones a manager set by hand: they are never
split again, but their seats count toward that waiter's load.
"""

from dataclasses import dataclass

# Sorts tables with no zone after the named zones.
_NO_ZONE = "~"


@dataclass(frozen=True)
class SplitTable:
    id: str
    name: str
    zone: str | None
    x: float | None
    y: float | None
    seats: int


def _rule_order(tables: list[SplitTable]) -> list[SplitTable]:
    """Placed tables by zone, then across the floor plan; unplaced ones last."""
    placed = [t for t in tables if t.x is not None and t.y is not None]
    unplaced = [t for t in tables if t.x is None or t.y is None]
    placed.sort(key=lambda t: (t.zone or _NO_ZONE, t.x, t.y, t.name))
    unplaced.sort(key=lambda t: t.name)
    return placed + unplaced


def split_by_rule(
    tables: list[SplitTable], server_ids: list[str], fixed: dict[str, str]
) -> dict[str, str]:
    """Give every table not in `fixed` to a waiter, in contiguous blocks.

    Each waiter's share of seats is the restaurant's total divided evenly,
    minus the seats of the tables already fixed to them. Waiters fill in turn
    along the rule order, and the last one takes whatever is left.
    """
    if not server_ids:
        return {}
    servers = sorted(server_ids)
    total_seats = sum(t.seats for t in tables)
    fixed_seats = {s: 0 for s in servers}
    seats_by_table = {t.id: t.seats for t in tables}
    for table_id, server in fixed.items():
        if server in fixed_seats:
            fixed_seats[server] += seats_by_table.get(table_id, 0)
    share = total_seats / len(servers)
    target = {s: max(0.0, share - fixed_seats[s]) for s in servers}

    split: dict[str, str] = {}
    given = {s: 0 for s in servers}
    current = 0
    for table in _rule_order([t for t in tables if t.id not in fixed]):
        while (
            current < len(servers) - 1
            and given[servers[current]] >= target[servers[current]]
        ):
            current += 1
        server = servers[current]
        split[table.id] = server
        given[server] += table.seats
    return split


def check_split(
    answer: dict[str, str],
    tables: list[SplitTable],
    server_ids: list[str],
    fixed: dict[str, str],
) -> dict[str, str] | None:
    """The answer if it gives each free table to a known waiter, else None."""
    free = {t.id for t in tables if t.id not in fixed}
    if set(answer) != free:
        return None
    known = set(server_ids)
    if any(server not in known for server in answer.values()):
        return None
    return answer
