"""Tests for SchemaInspector and DatabaseConnector."""

from __future__ import annotations

import pytest
import sqlalchemy as sa

from omegasql.db.connector import DatabaseConnector
from omegasql.db.schema import SchemaInspector
from omegasql.models import SchemaInfo


# ---------------------------------------------------------------------------
# SchemaInspector
# ---------------------------------------------------------------------------


class TestSchemaInspector:
    def test_reflects_all_tables(self, sqlite_engine):
        insp = SchemaInspector(sqlite_engine)
        schema = insp.inspect()
        assert isinstance(schema, SchemaInfo)
        table_names = {t.name for t in schema.tables}
        assert "employees" in table_names
        assert "departments" in table_names

    def test_reflects_columns(self, sqlite_engine):
        insp = SchemaInspector(sqlite_engine)
        schema = insp.inspect()
        emp = next(t for t in schema.tables if t.name == "employees")
        col_names = {c.name for c in emp.columns}
        assert col_names == {"id", "name", "department_id", "salary"}

    def test_detects_primary_key(self, sqlite_engine):
        insp = SchemaInspector(sqlite_engine)
        schema = insp.inspect()
        emp = next(t for t in schema.tables if t.name == "employees")
        pk_cols = [c for c in emp.columns if c.primary_key]
        assert len(pk_cols) == 1
        assert pk_cols[0].name == "id"

    def test_detects_foreign_key(self, sqlite_engine):
        insp = SchemaInspector(sqlite_engine)
        schema = insp.inspect()
        emp = next(t for t in schema.tables if t.name == "employees")
        fk_col = next(c for c in emp.columns if c.name == "department_id")
        assert fk_col.foreign_key is not None
        assert "departments" in fk_col.foreign_key

    def test_include_tables_filter(self, sqlite_engine):
        insp = SchemaInspector(sqlite_engine, include_tables=["employees"])
        schema = insp.inspect()
        assert len(schema.tables) == 1
        assert schema.tables[0].name == "employees"

    def test_exclude_tables_filter(self, sqlite_engine):
        insp = SchemaInspector(sqlite_engine, exclude_tables=["departments"])
        schema = insp.inspect()
        table_names = {t.name for t in schema.tables}
        assert "departments" not in table_names
        assert "employees" in table_names

    def test_dialect_reported(self, sqlite_engine):
        schema = SchemaInspector(sqlite_engine).inspect()
        assert schema.dialect == "sqlite"


class TestSchemaInfoPromptText:
    def test_prompt_text_contains_table_name(self, sqlite_engine):
        schema = SchemaInspector(sqlite_engine).inspect()
        text = schema.to_prompt_text()
        assert "employees" in text
        assert "departments" in text

    def test_prompt_text_contains_column_info(self, sqlite_engine):
        schema = SchemaInspector(sqlite_engine).inspect()
        text = schema.to_prompt_text()
        assert "salary" in text
        assert "PRIMARY KEY" in text


# ---------------------------------------------------------------------------
# DatabaseConnector
# ---------------------------------------------------------------------------


class TestDatabaseConnector:
    def test_execute_select(self):
        with DatabaseConnector("sqlite:///:memory:") as db:
            db.execute("CREATE TABLE t (id INTEGER, val TEXT)")
            db.execute("INSERT INTO t VALUES (1, 'hello')")
            rows = db.execute("SELECT * FROM t")
        assert rows == [{"id": 1, "val": "hello"}]

    def test_execute_returns_empty_for_dml(self):
        with DatabaseConnector("sqlite:///:memory:") as db:
            db.execute("CREATE TABLE t (id INTEGER)")
            result = db.execute("INSERT INTO t VALUES (1)")
        assert result == []

    def test_dialect_property(self):
        db = DatabaseConnector("sqlite:///:memory:")
        assert db.dialect == "sqlite"
        db.dispose()

    def test_context_manager(self):
        with DatabaseConnector("sqlite:///:memory:") as db:
            rows = db.execute("SELECT 1 AS n")
        assert rows == [{"n": 1}]
