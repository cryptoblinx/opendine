"""The fixed rule that splits tables among waiters, and the split checker."""

from app.services.waiter_split import SplitTable, check_split, split_by_rule


def _row(n, seats=2, zone="indoor", y=0.0):
    return [
        SplitTable(f"t{i}", f"Table {i}", zone, float(i), y, seats) for i in range(n)
    ]


def _load(split, tables, server):
    seats = {t.id: t.seats for t in tables}
    return sum(seats[t] for t, s in split.items() if s == server)


def test_rule_two_servers_get_contiguous_blocks():
    tables = _row(4)
    assert split_by_rule(tables, ["a", "b"], {}) == {
        "t0": "a",
        "t1": "a",
        "t2": "b",
        "t3": "b",
    }


def test_rule_balances_seats():
    seats = [8, 2, 2, 2, 2]
    tables = [
        SplitTable(f"t{i}", f"Table {i}", "indoor", float(i), 0.0, s)
        for i, s in enumerate(seats)
    ]
    split = split_by_rule(tables, ["a", "b"], {})
    assert set(split.values()) == {"a", "b"}
    assert abs(_load(split, tables, "a") - _load(split, tables, "b")) <= 8


def test_rule_keeps_zones_together():
    tables = [
        SplitTable("i0", "I0", "indoor", 0.0, 0.0, 2),
        SplitTable("t0", "T0", "terrace", 1.0, 0.0, 2),
        SplitTable("i1", "I1", "indoor", 2.0, 0.0, 2),
        SplitTable("t1", "T1", "terrace", 3.0, 0.0, 2),
    ]
    split = split_by_rule(tables, ["a", "b"], {})
    zone = {t.id: t.zone for t in tables}
    for server in ("a", "b"):
        zones = {zone[t] for t, s in split.items() if s == server}
        assert len(zones) == 1


def test_rule_unpositioned_tables_are_split_too():
    tables = [SplitTable(f"t{i}", f"Table {i}", None, None, None, 4) for i in range(3)]
    assert split_by_rule(tables, ["a"], {}) == {"t0": "a", "t1": "a", "t2": "a"}


def test_rule_fixed_tables_excluded_and_counted():
    tables = [SplitTable("t0", "Table 0", "indoor", 0.0, 0.0, 8)] + [
        SplitTable(f"t{i}", f"Table {i}", "indoor", float(i), 0.0, 2)
        for i in range(1, 6)
    ]
    split = split_by_rule(tables, ["a", "b"], {"t0": "a"})
    assert "t0" not in split
    assert set(split) == {"t1", "t2", "t3", "t4", "t5"}
    a_rest = sum(1 for s in split.values() if s == "a")
    b_rest = sum(1 for s in split.values() if s == "b")
    assert b_rest > a_rest


def test_rule_no_servers_returns_empty():
    assert split_by_rule(_row(3), [], {}) == {}


def test_check_rejects_duplicate_missing_unknown_and_fixed():
    tables = _row(3)
    servers = ["a", "b"]
    fixed = {"t2": "a"}
    # a free table missing
    assert check_split({"t0": "a"}, tables, servers, fixed) is None
    # an unknown table
    assert (
        check_split({"t0": "a", "t1": "b", "tX": "a"}, tables, servers, fixed) is None
    )
    # an unknown waiter
    assert check_split({"t0": "a", "t1": "z"}, tables, servers, fixed) is None
    # a fixed table included
    assert (
        check_split({"t0": "a", "t1": "b", "t2": "b"}, tables, servers, fixed) is None
    )


def test_check_accepts_valid_answer():
    tables = _row(3)
    answer = {"t0": "a", "t1": "b"}
    assert check_split(answer, tables, ["a", "b"], {"t2": "a"}) == answer
