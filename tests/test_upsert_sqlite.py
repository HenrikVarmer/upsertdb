import sqlite3

import pytest

from upsertdb import upsert


def _conn():
    c = sqlite3.connect(":memory:")
    c.execute("CREATE TABLE events (id INTEGER PRIMARY KEY, name TEXT, ts INTEGER)")
    return c


def test_insert_then_update():
    conn = _conn()
    n = upsert(conn, "events", [{"id": 1, "name": "a", "ts": 10}], keys=["id"])
    assert n == 1

    # overlapping id -> update; new id -> insert
    upsert(conn, "events", [
        {"id": 1, "name": "A", "ts": 20},
        {"id": 2, "name": "b", "ts": 30},
    ], keys=["id"])

    rows = dict((r[0], (r[1], r[2])) for r in conn.execute("SELECT id, name, ts FROM events"))
    assert rows == {1: ("A", 20), 2: ("b", 30)}   # row 1 updated, row 2 inserted


def test_composite_key():
    conn = sqlite3.connect(":memory:")
    conn.execute("CREATE TABLE m (a INTEGER, b INTEGER, v TEXT, PRIMARY KEY (a, b))")
    upsert(conn, "m", [{"a": 1, "b": 1, "v": "x"}], keys=["a", "b"])
    upsert(conn, "m", [{"a": 1, "b": 1, "v": "y"}, {"a": 1, "b": 2, "v": "z"}], keys=["a", "b"])
    rows = sorted(conn.execute("SELECT a, b, v FROM m"))
    assert rows == [(1, 1, "y"), (1, 2, "z")]


def test_dialect_autodetected_sqlite():
    from upsertdb import detect_dialect
    assert detect_dialect(sqlite3.connect(":memory:")) == "sqlite"


def test_empty_rows_noop():
    assert upsert(_conn(), "events", [], keys=["id"]) == 0


def test_missing_key_raises():
    with pytest.raises(ValueError):
        upsert(_conn(), "events", [{"name": "a"}], keys=["id"])
