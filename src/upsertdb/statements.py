"""Dialect-aware SQL builders for upserts. Pure string construction — no I/O."""

from __future__ import annotations

from typing import Sequence

__all__ = ["quote_ident", "placeholder", "build_upsert", "build_merge_statement", "DIALECTS"]

DIALECTS = ("sqlite", "postgresql", "mysql", "mssql")


def quote_ident(name: str, dialect: str) -> str:
    """Quote an identifier for the given dialect, escaping the close-quote."""
    if dialect == "mysql":
        return "`" + name.replace("`", "``") + "`"
    if dialect == "mssql":
        return "[" + name.replace("]", "]]") + "]"
    # sqlite / postgresql: ANSI double quotes
    return '"' + name.replace('"', '""') + '"'


def placeholder(dialect: str) -> str:
    """DB-API parameter placeholder for the dialect's usual driver."""
    return "%s" if dialect in ("postgresql", "mysql") else "?"


def _qualified(schema, table, dialect):
    t = quote_ident(table, dialect)
    return f"{quote_ident(schema, dialect)}.{t}" if schema else t


def build_upsert(dialect: str, table: str, columns: Sequence[str],
                 keys: Sequence[str], schema: str | None = None) -> str:
    """Build an INSERT-or-update ("upsert") statement.

    Rows are inserted; on a key conflict the non-key columns are updated.
    Placeholders follow the dialect's driver convention (``?`` or ``%s``).
    """
    if dialect not in DIALECTS:
        raise ValueError(f"unsupported dialect {dialect!r}; choose from {DIALECTS}")
    if not keys:
        raise ValueError("`keys` must contain at least one column to match on.")
    columns = list(columns)
    key_set = set(keys)
    update_cols = [c for c in columns if c not in key_set]

    q = lambda c: quote_ident(c, dialect)
    ph = placeholder(dialect)
    target = _qualified(schema, table, dialect)
    cols_sql = ", ".join(q(c) for c in columns)
    vals_sql = ", ".join([ph] * len(columns))
    insert = f"INSERT INTO {target} ({cols_sql}) VALUES ({vals_sql})"

    if dialect == "mssql":
        # SQL Server has no ON CONFLICT; a single-row MERGE using the VALUES row.
        return build_merge_statement(schema, table, keys, update_cols, values_inline=True)

    if dialect == "mysql":
        if update_cols:
            sets = ", ".join(f"{q(c)} = VALUES({q(c)})" for c in update_cols)
            return f"{insert} ON DUPLICATE KEY UPDATE {sets}"
        # nothing to update -> keep existing row
        first = q(keys[0])
        return f"{insert} ON DUPLICATE KEY UPDATE {first} = {first}"

    # sqlite / postgresql
    conflict = ", ".join(q(c) for c in keys)
    if update_cols:
        sets = ", ".join(f"{q(c)} = excluded.{q(c)}" for c in update_cols)
        return f"{insert} ON CONFLICT ({conflict}) DO UPDATE SET {sets}"
    return f"{insert} ON CONFLICT ({conflict}) DO NOTHING"


def build_merge_statement(schema: str | None, table: str, keys: Sequence[str],
                          values: Sequence[str], delete: bool = False,
                          values_inline: bool = False) -> str:
    """Build a T-SQL ``MERGE`` (SQL Server), ported from the R upsertR package.

    By default the source is the staging table ``<table>_temp``. With
    ``values_inline=True`` the source is a single ``VALUES`` row (parameterised),
    for a one-statement upsert.
    """
    if not keys:
        raise ValueError("`keys` must contain at least one column to match on.")
    q = lambda c: quote_ident(c, "mssql")
    target = _qualified(schema, table, "mssql")
    all_cols = list(keys) + list(values)

    if values_inline:
        cols = ", ".join(q(c) for c in all_cols)
        src = f"(VALUES ({', '.join(['?'] * len(all_cols))})) AS s ({cols})"
    else:
        src = f"{_qualified(schema, table + '_temp', 'mssql')} AS s"

    on = " AND ".join(f"t.{q(k)} = s.{q(k)}" for k in keys)
    clauses = [f"MERGE INTO {target} AS t", f"USING {src}", f"ON {on}"]
    if values:
        sets = ", ".join(f"t.{q(c)} = s.{q(c)}" for c in values)
        clauses += ["WHEN MATCHED THEN UPDATE SET", sets]
    ins_cols = ", ".join(q(c) for c in all_cols)
    ins_vals = ", ".join(f"s.{q(c)}" for c in all_cols)
    clauses += ["WHEN NOT MATCHED BY TARGET THEN",
                f"INSERT ({ins_cols})", f"VALUES ({ins_vals})"]
    if delete:
        clauses.append("WHEN NOT MATCHED BY SOURCE THEN DELETE")
    return "\n".join(clauses) + ";"
