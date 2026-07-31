"""OmegaSQL – The last puzzle piece connecting LLMs and relational databases.

Core entry point: ``OmegaAgent``.
"""

from __future__ import annotations

import logging
from typing import Any

from tabulate import tabulate

from omegasql.db.connector import DatabaseConnector
from omegasql.db.schema import SchemaInspector
from omegasql.llm.client import BaseLLMClient
from omegasql.llm.prompts import build_system_prompt
from omegasql.models import Message, QueryResult, Role, SafetyMode, SchemaInfo
from omegasql.safety.validator import SQLValidator, ValidationError

logger = logging.getLogger(__name__)


class OmegaAgent:
    """Conversational SQL agent powered by an LLM.

    ``OmegaAgent`` orchestrates four sub-systems:

    1. **DatabaseConnector** – executes validated SQL and manages the
       connection pool.
    2. **SchemaInspector** – reflects the live database schema and renders
       it as a concise text block for the LLM context.
    3. **LLM client** – any object that implements ``BaseLLMClient``;
       ``OpenAIClient`` is the bundled implementation.
    4. **SQLValidator** – enforces the configured ``SafetyMode`` before any
       SQL reaches the database.

    Parameters
    ----------
    db_url:
        SQLAlchemy database URL, e.g. ``"sqlite:///app.db"`` or
        ``"******host/mydb"``.
    llm_client:
        An instance of ``BaseLLMClient`` (or any duck-typed equivalent).
    safety_mode:
        Enforcement level.  Defaults to ``SafetyMode.SAFE``.
    include_tables:
        Whitelist of table names to expose to the LLM.
    exclude_tables:
        Blacklist of table names to hide from the LLM.
    max_history:
        Maximum number of *user+assistant* message pairs kept in the
        rolling conversation window.  Older messages are dropped.
        Set to ``0`` for unlimited history (uses more tokens).
    db_connect_args:
        Extra keyword arguments forwarded to ``sqlalchemy.create_engine``.
    """

    def __init__(
        self,
        db_url: str,
        llm_client: BaseLLMClient,
        safety_mode: SafetyMode = SafetyMode.SAFE,
        include_tables: list[str] | None = None,
        exclude_tables: list[str] | None = None,
        max_history: int = 20,
        **db_connect_args: Any,
    ) -> None:
        self._connector = DatabaseConnector(db_url, **db_connect_args)
        self._llm = llm_client
        self._safety_mode = safety_mode
        self._validator = SQLValidator(mode=safety_mode, dialect=self._connector.dialect)
        self._max_history = max_history

        # Reflect schema once at startup.
        inspector = SchemaInspector(
            self._connector.engine,
            include_tables=include_tables,
            exclude_tables=exclude_tables,
        )
        self._schema: SchemaInfo = inspector.inspect()

        # Build the immutable system prompt.
        self._system_prompt = build_system_prompt(
            self._schema, self._safety_mode.value
        )

        # Rolling conversation history (user + assistant turns only).
        self._history: list[Message] = []

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    @property
    def schema(self) -> SchemaInfo:
        """The reflected database schema."""
        return self._schema

    def chat(self, user_message: str) -> QueryResult:
        """Process a natural-language query and return a ``QueryResult``.

        This is the primary entry point for interactive use.  Each call
        appends to the rolling conversation window so the LLM has context
        from previous turns.

        Parameters
        ----------
        user_message:
            A natural-language question or instruction from the user.

        Returns
        -------
        QueryResult
            Contains the generated SQL, result rows, column names, row
            count, a plain-language explanation, and any error information.
        """
        logger.debug("User: %s", user_message)

        # Build the full message list for this turn.
        messages = self._build_messages(user_message)

        # Call the LLM.
        try:
            assistant_reply = self._llm.chat(messages)
        except Exception as exc:  # noqa: BLE001
            logger.exception("LLM call failed")
            return self._error_result(user_message, None, f"LLM error: {exc}")

        logger.debug("Assistant: %s", assistant_reply)

        # Extract SQL from the reply.
        sql = SQLValidator.extract_sql(assistant_reply)

        # Extract explanation (everything except the code fence).
        explanation = self._extract_explanation(assistant_reply)

        # Update conversation history.
        self._append_to_history(user_message, assistant_reply)

        if sql is None:
            # No SQL found – return the LLM text as an informational reply.
            return QueryResult(
                natural_language_query=user_message,
                sql=None,
                rows=[],
                columns=[],
                row_count=0,
                explanation=explanation or assistant_reply,
            )

        # Validate the SQL.
        try:
            validated_sql = self._validator.validate(sql)
        except ValidationError as exc:
            logger.warning("SQL validation failed: %s", exc)
            return self._error_result(user_message, sql, f"Safety violation: {exc}")

        # Execute.
        try:
            rows = self._connector.execute(validated_sql)
        except Exception as exc:  # noqa: BLE001
            logger.warning("SQL execution failed: %s", exc)
            return self._error_result(user_message, validated_sql, f"Execution error: {exc}")

        columns = list(rows[0].keys()) if rows else []
        return QueryResult(
            natural_language_query=user_message,
            sql=validated_sql,
            rows=rows,
            columns=columns,
            row_count=len(rows),
            explanation=explanation or assistant_reply,
        )

    def reset(self) -> None:
        """Clear the conversation history."""
        self._history.clear()

    def refresh_schema(
        self,
        include_tables: list[str] | None = None,
        exclude_tables: list[str] | None = None,
    ) -> None:
        """Re-inspect the database schema and rebuild the system prompt.

        Useful when DDL changes are made during a session.

        Parameters
        ----------
        include_tables:
            New table whitelist.  Falls back to the constructor value when
            ``None``.
        exclude_tables:
            New table blacklist.  Falls back to the constructor value when
            ``None``.
        """
        inspector = SchemaInspector(
            self._connector.engine,
            include_tables=include_tables,
            exclude_tables=exclude_tables,
        )
        self._schema = inspector.inspect()
        self._system_prompt = build_system_prompt(self._schema, self._safety_mode.value)

    def display(self, result: QueryResult) -> str:
        """Format a ``QueryResult`` as a human-readable table string.

        Parameters
        ----------
        result:
            The result to format.

        Returns
        -------
        str
            A formatted table followed by the explanation.
        """
        lines: list[str] = []
        if result.sql:
            lines.append(f"SQL:\n{result.sql}\n")
        if result.error:
            lines.append(f"Error: {result.error}")
        elif result.rows:
            lines.append(
                tabulate(result.rows, headers="keys", tablefmt="github")
            )
            lines.append(f"\n{result.row_count} row(s) returned.")
        else:
            lines.append("(no rows returned)")
        if result.explanation:
            lines.append(f"\n{result.explanation}")
        return "\n".join(lines)

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _build_messages(self, user_message: str) -> list[Message]:
        messages: list[Message] = [Message(role=Role.SYSTEM, content=self._system_prompt)]
        messages.extend(self._history)
        messages.append(Message(role=Role.USER, content=user_message))
        return messages

    def _append_to_history(self, user_message: str, assistant_reply: str) -> None:
        self._history.append(Message(role=Role.USER, content=user_message))
        self._history.append(Message(role=Role.ASSISTANT, content=assistant_reply))
        # Trim to max_history pairs (2 messages per pair).
        if self._max_history > 0:
            max_messages = self._max_history * 2
            if len(self._history) > max_messages:
                self._history = self._history[-max_messages:]

    @staticmethod
    def _extract_explanation(text: str) -> str:
        """Remove SQL code fences and return the surrounding text."""
        import re

        cleaned = re.sub(r"```(?:sql|SQL)?\s*\n?[\s\S]+?```", "", text, flags=re.IGNORECASE)
        return cleaned.strip()

    @staticmethod
    def _error_result(query: str, sql: str | None, error: str) -> QueryResult:
        return QueryResult(
            natural_language_query=query,
            sql=sql,
            rows=[],
            columns=[],
            row_count=0,
            explanation="",
            error=error,
        )

    # ------------------------------------------------------------------
    # Context manager support
    # ------------------------------------------------------------------

    def __enter__(self) -> OmegaAgent:
        return self

    def __exit__(self, *_: Any) -> None:
        self._connector.dispose()
