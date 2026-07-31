"""Database connector: executes SQL and manages the connection lifecycle."""

from __future__ import annotations

from typing import Any

import sqlalchemy as sa
from sqlalchemy import text


class DatabaseConnector:
    """Thin wrapper around a SQLAlchemy engine.

    Parameters
    ----------
    url:
        A SQLAlchemy database URL, e.g.
        ``"sqlite:///mydb.db"`` or
        ``"******host/dbname"``.
    connect_args:
        Extra keyword arguments forwarded to ``create_engine``.
    """

    def __init__(self, url: str, **connect_args: Any) -> None:
        self._url = url
        self._engine = sa.create_engine(url, **connect_args)

    # ------------------------------------------------------------------
    # Properties
    # ------------------------------------------------------------------

    @property
    def engine(self) -> sa.Engine:
        return self._engine

    @property
    def dialect(self) -> str:
        return self._engine.dialect.name

    # ------------------------------------------------------------------
    # Query execution
    # ------------------------------------------------------------------

    def execute(self, sql: str, params: dict[str, Any] | None = None) -> list[dict[str, Any]]:
        """Execute *sql* and return all rows as a list of dicts.

        Parameters
        ----------
        sql:
            The SQL statement to execute.
        params:
            Optional bind parameters (used with ``:name`` placeholders).

        Returns
        -------
        list[dict[str, Any]]
            A list of row dicts.  Empty list for statements that produce no
            result set (e.g. INSERT / UPDATE).
        """
        with self._engine.connect() as conn:
            result = conn.execute(text(sql), params or {})
            conn.commit()
            if result.returns_rows:
                keys = list(result.keys())
                return [dict(zip(keys, row, strict=True)) for row in result.fetchall()]
            return []

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------

    def dispose(self) -> None:
        """Release all pooled connections."""
        self._engine.dispose()

    def __enter__(self) -> DatabaseConnector:
        return self

    def __exit__(self, *_: Any) -> None:
        self.dispose()
