"""Core data models for OmegaSQL."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class Role(str, Enum):
    """Conversation participant roles."""

    SYSTEM = "system"
    USER = "user"
    ASSISTANT = "assistant"


class SafetyMode(str, Enum):
    """SQL execution safety levels.

    READ_ONLY  – Only SELECT statements are permitted.
    SAFE       – DML (INSERT/UPDATE/DELETE) is allowed; DDL (DROP/TRUNCATE/…)
                 is blocked.
    UNRESTRICTED – All statements are forwarded to the database as-is.
                   Use only in fully trusted, sandboxed environments.
    """

    READ_ONLY = "read_only"
    SAFE = "safe"
    UNRESTRICTED = "unrestricted"


@dataclass
class Message:
    """A single message in the conversation history."""

    role: Role
    content: str

    def to_dict(self) -> dict[str, str]:
        return {"role": self.role.value, "content": self.content}


@dataclass
class ColumnInfo:
    """Metadata for a single database column."""

    name: str
    type: str
    nullable: bool
    primary_key: bool
    foreign_key: str | None = None  # "other_table.other_column"
    comment: str | None = None


@dataclass
class TableInfo:
    """Metadata for a single database table."""

    name: str
    columns: list[ColumnInfo] = field(default_factory=list)
    comment: str | None = None


@dataclass
class SchemaInfo:
    """Full schema metadata returned by SchemaInspector."""

    dialect: str
    tables: list[TableInfo] = field(default_factory=list)

    def to_prompt_text(self) -> str:
        """Render the schema as a concise text block suitable for an LLM prompt."""
        lines: list[str] = [f"Database dialect: {self.dialect}", ""]
        for tbl in self.tables:
            header = f"Table: {tbl.name}"
            if tbl.comment:
                header += f"  -- {tbl.comment}"
            lines.append(header)
            for col in tbl.columns:
                parts = [f"  {col.name} {col.type}"]
                flags: list[str] = []
                if col.primary_key:
                    flags.append("PRIMARY KEY")
                if not col.nullable:
                    flags.append("NOT NULL")
                if col.foreign_key:
                    flags.append(f"REFERENCES {col.foreign_key}")
                if col.comment:
                    flags.append(f"-- {col.comment}")
                if flags:
                    parts.append(" | " + ", ".join(flags))
                lines.append("".join(parts))
            lines.append("")
        return "\n".join(lines).rstrip()


@dataclass
class QueryResult:
    """The outcome of a single conversational turn."""

    natural_language_query: str
    sql: str | None
    rows: list[dict[str, Any]]
    columns: list[str]
    row_count: int
    explanation: str
    error: str | None = None

    @property
    def success(self) -> bool:
        return self.error is None
