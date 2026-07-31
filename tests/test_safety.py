"""Tests for the SQLValidator."""

from __future__ import annotations

import pytest

from omegasql.models import SafetyMode
from omegasql.safety.validator import SQLValidator, ValidationError


# ---------------------------------------------------------------------------
# SQLValidator.validate
# ---------------------------------------------------------------------------


class TestReadOnlyMode:
    validator = SQLValidator(mode=SafetyMode.READ_ONLY)

    def test_select_allowed(self):
        sql = "SELECT * FROM employees WHERE salary > 50000"
        assert self.validator.validate(sql) == sql

    def test_select_with_join_allowed(self):
        sql = (
            "SELECT e.name, d.name FROM employees e "
            "JOIN departments d ON e.department_id = d.id"
        )
        assert self.validator.validate(sql) == sql

    def test_insert_blocked(self):
        with pytest.raises(ValidationError, match="Only SELECT"):
            self.validator.validate("INSERT INTO employees VALUES (4, 'Dan', 1, 70000)")

    def test_update_blocked(self):
        with pytest.raises(ValidationError, match="Only SELECT"):
            self.validator.validate("UPDATE employees SET salary = 0 WHERE id = 1")

    def test_delete_blocked(self):
        with pytest.raises(ValidationError, match="Only SELECT"):
            self.validator.validate("DELETE FROM employees WHERE id = 1")

    def test_drop_blocked(self):
        with pytest.raises(ValidationError, match="Only SELECT"):
            self.validator.validate("DROP TABLE employees")

    def test_empty_sql_raises(self):
        with pytest.raises(ValidationError, match="Empty SQL"):
            self.validator.validate("   ")


class TestSafeMode:
    validator = SQLValidator(mode=SafetyMode.SAFE)

    def test_select_allowed(self):
        sql = "SELECT id FROM employees"
        assert self.validator.validate(sql) == sql

    def test_insert_allowed(self):
        sql = "INSERT INTO departments (id, name) VALUES (3, 'HR')"
        assert self.validator.validate(sql) == sql

    def test_update_with_where_allowed(self):
        sql = "UPDATE employees SET salary = 100000 WHERE id = 1"
        assert self.validator.validate(sql) == sql

    def test_update_without_where_blocked(self):
        with pytest.raises(ValidationError, match="WHERE clause"):
            self.validator.validate("UPDATE employees SET salary = 0")

    def test_delete_with_where_allowed(self):
        sql = "DELETE FROM employees WHERE id = 99"
        assert self.validator.validate(sql) == sql

    def test_delete_without_where_blocked(self):
        with pytest.raises(ValidationError, match="WHERE clause"):
            self.validator.validate("DELETE FROM employees")

    def test_drop_blocked(self):
        with pytest.raises(ValidationError, match="DDL statement"):
            self.validator.validate("DROP TABLE employees")

    def test_truncate_blocked(self):
        with pytest.raises(ValidationError, match="DDL statement"):
            self.validator.validate("TRUNCATE TABLE employees")

    def test_create_blocked(self):
        with pytest.raises(ValidationError, match="DDL statement"):
            self.validator.validate("CREATE TABLE tmp (id INT)")


class TestUnrestrictedMode:
    validator = SQLValidator(mode=SafetyMode.UNRESTRICTED)

    def test_drop_allowed(self):
        # Unrestricted lets everything through.
        sql = "DROP TABLE employees"
        assert self.validator.validate(sql) == sql

    def test_select_allowed(self):
        sql = "SELECT 1"
        assert self.validator.validate(sql) == sql

    def test_delete_without_where_allowed(self):
        sql = "DELETE FROM employees"
        assert self.validator.validate(sql) == sql


# ---------------------------------------------------------------------------
# SQLValidator.extract_sql
# ---------------------------------------------------------------------------


class TestExtractSQL:
    def test_fenced_sql_block(self):
        text = "Here is the query:\n```sql\nSELECT 1;\n```\nDone."
        assert SQLValidator.extract_sql(text) == "SELECT 1;"

    def test_fenced_block_uppercase_tag(self):
        text = "```SQL\nSELECT * FROM t;\n```"
        assert SQLValidator.extract_sql(text) == "SELECT * FROM t;"

    def test_fenced_block_no_tag(self):
        text = "```\nSELECT id FROM users;\n```"
        assert SQLValidator.extract_sql(text) == "SELECT id FROM users;"

    def test_bare_select(self):
        text = "Run this: SELECT count(*) FROM orders;"
        sql = SQLValidator.extract_sql(text)
        assert sql is not None
        assert "SELECT" in sql.upper()

    def test_no_sql_returns_none(self):
        text = "I cannot help with that question."
        assert SQLValidator.extract_sql(text) is None
