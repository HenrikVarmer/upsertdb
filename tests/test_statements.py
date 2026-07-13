import pytest

from upsertdb import build_merge_statement, build_upsert, quote_ident


def test_quote_ident_per_dialect():
    assert quote_ident("tbl", "sqlite") == '"tbl"'
    assert quote_ident("tbl", "mysql") == "`tbl`"
    assert quote_ident("tbl", "mssql") == "[tbl]"
    assert quote_ident('a"b', "postgresql") == '"a""b"'


def test_sqlite_postgres_on_conflict():
    sql = build_upsert("sqlite", "events", ["id", "name", "ts"], ["id"])
    assert 'INSERT INTO "events" ("id", "name", "ts") VALUES (?, ?, ?)' in sql
    assert 'ON CONFLICT ("id") DO UPDATE SET "name" = excluded."name", "ts" = excluded."ts"' in sql

    pg = build_upsert("postgresql", "events", ["id", "name"], ["id"])
    assert "VALUES (%s, %s)" in pg
    assert 'ON CONFLICT ("id") DO UPDATE SET "name" = excluded."name"' in pg


def test_mysql_on_duplicate_key():
    sql = build_upsert("mysql", "events", ["id", "name", "ts"], ["id"])
    assert "INSERT INTO `events` (`id`, `name`, `ts`) VALUES (%s, %s, %s)" in sql
    assert "ON DUPLICATE KEY UPDATE `name` = VALUES(`name`), `ts` = VALUES(`ts`)" in sql


def test_all_key_columns_do_nothing():
    sql = build_upsert("sqlite", "t", ["a", "b"], ["a", "b"])
    assert "DO NOTHING" in sql


def test_mssql_merge():
    sql = build_upsert("mssql", "events", ["id", "name", "ts"], ["id"])
    assert "MERGE INTO [events] AS t" in sql
    assert "WHEN MATCHED THEN UPDATE SET" in sql
    assert "WHEN NOT MATCHED BY TARGET THEN" in sql

    staged = build_merge_statement("dbo", "events", ["id"], ["name", "ts"], delete=True)
    assert "USING [dbo].[events_temp] AS s" in staged
    assert "WHEN NOT MATCHED BY SOURCE THEN DELETE" in staged


def test_unknown_dialect_and_missing_keys():
    with pytest.raises(ValueError):
        build_upsert("oracle", "t", ["a"], ["a"])
    with pytest.raises(ValueError):
        build_upsert("sqlite", "t", ["a"], [])
