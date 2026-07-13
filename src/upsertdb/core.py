"""Execute upserts over any PEP-249 (DB-API 2.0) connection."""

from __future__ import annotations

from typing import Iterable, Mapping, Optional, Sequence

from .statements import build_upsert

__all__ = ["upsert", "detect_dialect"]

_DRIVER_DIALECT = {
    "sqlite3": "sqlite", "pysqlite": "sqlite",
    "psycopg2": "postgresql", "psycopg": "postgresql", "asyncpg": "postgresql",
    "pymysql": "mysql", "MySQLdb": "mysql", "mysql": "mysql",
    "pyodbc": "mssql", "pymssql": "mssql",
}


def detect_dialect(conn) -> Optional[str]:
    """Best-effort dialect detection from the connection's driver module."""
    mod = type(conn).__module__.split(".")[0]
    return _DRIVER_DIALECT.get(mod)


def upsert(conn, table: str, rows: Iterable[Mapping], keys: Sequence[str],
           *, dialect: Optional[str] = None, columns: Optional[Sequence[str]] = None,
           schema: Optional[str] = None, commit: bool = True) -> int:
    """Upsert ``rows`` into ``table`` over a DB-API connection.

    Parameters
    ----------
    conn:
        A DB-API 2.0 connection (``sqlite3``, ``psycopg2``, ``pyodbc``, …).
    table:
        Target table name (optionally with ``schema``).
    rows:
        Iterable of mappings (dicts). All rows must share the same columns.
    keys:
        Columns that identify a row (must be a unique/primary key in the table).
    dialect:
        ``"sqlite"``/``"postgresql"``/``"mysql"``/``"mssql"``. Auto-detected from
        the driver when omitted.

    Returns
    -------
    int
        Number of rows sent.
    """
    rows = list(rows)
    if not rows:
        return 0
    dialect = dialect or detect_dialect(conn) or "sqlite"
    columns = list(columns) if columns else list(rows[0].keys())

    missing = set(keys) - set(columns)
    if missing:
        raise ValueError(f"key column(s) {sorted(missing)} not present in rows")

    sql = build_upsert(dialect, table, columns, keys, schema=schema)
    params = [tuple(r[c] for c in columns) for r in rows]

    cur = conn.cursor()
    try:
        cur.executemany(sql, params)
        if commit:
            conn.commit()
    finally:
        cur.close()
    return len(params)
