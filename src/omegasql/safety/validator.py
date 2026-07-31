"""SQL safety validator.

Validates SQL statements before they are forwarded to the database engine.
Three safety modes are supported (see ``omegasql.models.SafetyMode``).
"""

from __future__ import annotations

import re

import sqlglot
import sqlglot.expressions as exp

from omegasql.models import SafetyMode


class ValidationError(Exception):
    """Raised when a SQL statement violates the active safety policy."""


# Statements that can destroy or significantly alter schema / data in bulk.
_DDL_TYPES = (
    exp.Drop,
    exp.Create,
    exp.Alter,
    exp.TruncateTable,
    exp.Command,  # catches raw EXEC / CALL / arbitrary DDL sqlglot can't parse
)

_WRITE_DML_TYPES = (
    exp.Insert,
    exp.Update,
    exp.Delete,
    exp.Merge,
)


class SQLValidator:
    """Validates a SQL string against the configured safety mode.

    Parameters
    ----------
    mode:
        The enforcement level.  See ``SafetyMode`` for details.
    dialect:
        The SQL dialect used for parsing (e.g. ``"sqlite"``, ``"postgres"``).
        Defaults to standard SQL.
    """

    def __init__(
        self,
        mode: SafetyMode = SafetyMode.SAFE,
        dialect: str | None = None,
    ) -> None:
        self.mode = mode
        self.dialect = dialect

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def validate(self, sql: str) -> str:
        """Return the (stripped) SQL if valid, otherwise raise ``ValidationError``.

        Parameters
        ----------
        sql:
            The SQL string to validate.

        Returns
        -------
        str
            The stripped SQL string when it passes validation.

        Raises
        ------
        ValidationError
            When the statement violates the active safety policy.
        """
        sql = sql.strip()
        if not sql:
            raise ValidationError("Empty SQL statement.")

        if self.mode is SafetyMode.UNRESTRICTED:
            return sql

        statements = self._parse(sql)
        if not statements:
            raise ValidationError(f"Could not parse SQL statement: {sql[:200]!r}")

        for stmt in statements:
            self._check_statement(stmt, sql)

        return sql

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _parse(self, sql: str) -> list[exp.Expression]:
        try:
            return sqlglot.parse(sql, dialect=self.dialect, error_level=sqlglot.ErrorLevel.RAISE)
        except sqlglot.errors.ParseError as exc:
            raise ValidationError(f"SQL parse error: {exc}") from exc

    def _check_statement(self, stmt: exp.Expression, original: str) -> None:
        if self.mode is SafetyMode.READ_ONLY:
            if not isinstance(stmt, exp.Select):
                raise ValidationError(
                    f"Only SELECT statements are allowed in READ_ONLY mode. "
                    f"Got: {type(stmt).__name__}."
                )
            self._check_no_subquery_writes(stmt, original)
            return

        # SAFE mode: block DDL / schema-altering statements.
        if isinstance(stmt, _DDL_TYPES):
            raise ValidationError(
                f"DDL statement '{type(stmt).__name__}' is not permitted in SAFE mode. "
                "Use SafetyMode.UNRESTRICTED if you need schema changes."
            )

        # DELETE without WHERE is dangerous even in SAFE mode.
        if isinstance(stmt, exp.Delete):
            if not stmt.args.get("where"):
                raise ValidationError(
                    "DELETE without a WHERE clause is not permitted in SAFE mode."
                )

        # UPDATE without WHERE is dangerous.
        if isinstance(stmt, exp.Update):
            if not stmt.args.get("where"):
                raise ValidationError(
                    "UPDATE without a WHERE clause is not permitted in SAFE mode."
                )

    def _check_no_subquery_writes(self, stmt: exp.Expression, original: str) -> None:
        """Recursively check that no sub-expression is a write statement."""
        for node in stmt.walk():
            if isinstance(node, _WRITE_DML_TYPES + _DDL_TYPES):
                raise ValidationError(
                    f"Write operation '{type(node).__name__}' inside a SELECT is not "
                    "allowed in READ_ONLY mode."
                )

    # ------------------------------------------------------------------
    # Convenience: extract SQL from an LLM response
    # ------------------------------------------------------------------

    @staticmethod
    def extract_sql(text: str) -> str | None:
        """Extract the first SQL code block from an LLM response.

        Looks for a fenced Markdown code block (```sql … ```) first; falls
        back to a plain ``` … ``` block; finally tries to find a bare SELECT
        / INSERT / UPDATE / DELETE / WITH keyword as a last resort.

        Returns ``None`` if no SQL could be found.
        """
        # ``` sql ... ``` (with optional language tag)
        fenced = re.search(
            r"```(?:sql|SQL)?\s*\n?([\s\S]+?)```",
            text,
            re.IGNORECASE,
        )
        if fenced:
            return fenced.group(1).strip()

        # Bare SQL heuristic: look for a line starting with a DML/DQL keyword.
        bare = re.search(
            r"((?:SELECT|INSERT|UPDATE|DELETE|WITH|MERGE)\b[\s\S]+?;)",
            text,
            re.IGNORECASE,
        )
        if bare:
            return bare.group(1).strip()

        return None
