"""Database schema inspector.

Reflects the live database schema and renders it as a prompt-ready text block
for the LLM system prompt.
"""

from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy import inspect as sa_inspect

from omegasql.models import ColumnInfo, SchemaInfo, TableInfo


class SchemaInspector:
    """Inspects a live database and produces ``SchemaInfo``.

    Parameters
    ----------
    engine:
        A SQLAlchemy engine connected to the target database.
    include_tables:
        Whitelist of table names to inspect.  Inspects all tables when
        ``None`` (default).
    exclude_tables:
        Blacklist of table names to skip.  Applied after ``include_tables``.
    """

    def __init__(
        self,
        engine: sa.Engine,
        include_tables: list[str] | None = None,
        exclude_tables: list[str] | None = None,
    ) -> None:
        self._engine = engine
        self._include = set(include_tables) if include_tables else None
        self._exclude = set(exclude_tables or [])

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def inspect(self) -> SchemaInfo:
        """Reflect the database and return a ``SchemaInfo`` object."""
        insp = sa_inspect(self._engine)
        dialect = self._engine.dialect.name

        table_names = self._filter(insp.get_table_names())
        tables: list[TableInfo] = []

        for tname in sorted(table_names):
            tbl_comment = self._safe_table_comment(insp, tname)
            pk_set = set(insp.get_pk_constraint(tname).get("constrained_columns", []))
            fk_map = self._build_fk_map(insp, tname)
            columns: list[ColumnInfo] = []

            for col in insp.get_columns(tname):
                cname = col["name"]
                columns.append(
                    ColumnInfo(
                        name=cname,
                        type=str(col["type"]),
                        nullable=col.get("nullable", True),
                        primary_key=cname in pk_set,
                        foreign_key=fk_map.get(cname),
                        comment=col.get("comment"),
                    )
                )

            tables.append(TableInfo(name=tname, columns=columns, comment=tbl_comment))

        return SchemaInfo(dialect=dialect, tables=tables)

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _filter(self, names: list[str]) -> list[str]:
        if self._include is not None:
            names = [n for n in names if n in self._include]
        return [n for n in names if n not in self._exclude]

    @staticmethod
    def _safe_table_comment(insp: sa.Inspector, tname: str) -> str | None:
        try:
            return insp.get_table_comment(tname).get("text")
        except Exception:  # noqa: BLE001 – some dialects don't support comments
            return None

    @staticmethod
    def _build_fk_map(insp: sa.Inspector, tname: str) -> dict[str, str]:
        """Return {local_col: "ref_table.ref_col"} for all FKs on *tname*."""
        fk_map: dict[str, str] = {}
        for fk in insp.get_foreign_keys(tname):
            for local, referred_col in zip(
                fk["constrained_columns"],
                fk["referred_columns"],
                strict=True,
            ):
                fk_map[local] = f"{fk['referred_table']}.{referred_col}"
        return fk_map
