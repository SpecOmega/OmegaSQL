"""Tests for LLM system prompts."""

from __future__ import annotations

from omegasql.db.schema import SchemaInspector
from omegasql.llm.prompts import build_system_prompt
from omegasql.models import SafetyMode


class TestBuildSystemPrompt:
    def _get_schema(self, engine):
        return SchemaInspector(engine).inspect()

    def test_contains_table_name(self, sqlite_engine):
        schema = self._get_schema(sqlite_engine)
        prompt = build_system_prompt(schema, SafetyMode.SAFE.value)
        assert "employees" in prompt
        assert "departments" in prompt

    def test_contains_safety_note_for_read_only(self, sqlite_engine):
        schema = self._get_schema(sqlite_engine)
        prompt = build_system_prompt(schema, SafetyMode.READ_ONLY.value)
        assert "READ-ONLY" in prompt
        assert "Only SELECT" in prompt

    def test_contains_safety_note_for_safe(self, sqlite_engine):
        schema = self._get_schema(sqlite_engine)
        prompt = build_system_prompt(schema, SafetyMode.SAFE.value)
        assert "SAFE" in prompt
        assert "DDL" in prompt

    def test_contains_safety_note_for_unrestricted(self, sqlite_engine):
        schema = self._get_schema(sqlite_engine)
        prompt = build_system_prompt(schema, SafetyMode.UNRESTRICTED.value)
        assert "UNRESTRICTED" in prompt

    def test_dialect_in_prompt(self, sqlite_engine):
        schema = self._get_schema(sqlite_engine)
        prompt = build_system_prompt(schema, SafetyMode.SAFE.value)
        assert "sqlite" in prompt.lower()
