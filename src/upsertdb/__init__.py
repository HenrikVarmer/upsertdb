"""upsertdb — insert-or-update rows into a SQL table over any DB-API connection.

    import sqlite3
    from upsertdb import upsert

    conn = sqlite3.connect(":memory:")
    upsert(conn, "events", rows=[{"id": 1, "name": "a"}], keys=["id"])

Dialect-aware (SQLite, PostgreSQL, MySQL, SQL Server), zero dependencies —
bring your own driver.
"""

from __future__ import annotations

from .core import detect_dialect, upsert
from .statements import build_merge_statement, build_upsert, quote_ident

__version__ = "0.1.0"

__all__ = [
    "upsert", "detect_dialect",
    "build_upsert", "build_merge_statement", "quote_ident",
    "__version__",
]
