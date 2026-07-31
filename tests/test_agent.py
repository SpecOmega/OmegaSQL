"""End-to-end tests for OmegaAgent (using a mock LLM client)."""

from __future__ import annotations

from typing import Any

import pytest

from omegasql import OmegaAgent, QueryResult, SafetyMode
from omegasql.llm.client import BaseLLMClient
from omegasql.models import Message


# ---------------------------------------------------------------------------
# Mock LLM
# ---------------------------------------------------------------------------


class MockLLMClient(BaseLLMClient):
    """Deterministic mock that returns a pre-configured SQL wrapped in a code fence."""

    def __init__(self, responses: list[str]) -> None:
        self._responses = iter(responses)

    def chat(self, messages: list[Message], **kwargs: Any) -> str:
        return next(self._responses)


def _sql_response(sql: str, explanation: str = "Here is the result.") -> str:
    return f"```sql\n{sql}\n```\n{explanation}"


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def sample_db_url():
    """URL for an in-memory SQLite database with sample data."""
    import sqlalchemy as sa

    engine = sa.create_engine("sqlite:///:memory:")
    with engine.connect() as conn:
        conn.execute(sa.text("CREATE TABLE products (id INTEGER PRIMARY KEY, name TEXT, price REAL)"))
        conn.execute(sa.text("INSERT INTO products VALUES (1,'Widget',9.99),(2,'Gadget',29.99)"))
        conn.commit()
    engine.dispose()
    # Return a fresh URL so OmegaAgent creates its own engine.
    return "sqlite:///:memory:"


# ---------------------------------------------------------------------------
# Basic tests
# ---------------------------------------------------------------------------


class TestOmegaAgentBasics:
    def test_successful_select(self):
        sql = "SELECT 1 AS n"
        llm = MockLLMClient([_sql_response(sql)])
        with OmegaAgent("sqlite:///:memory:", llm) as agent:
            result = agent.chat("Give me one row")
        assert isinstance(result, QueryResult)
        assert result.success
        assert result.sql == sql
        assert result.rows == [{"n": 1}]
        assert result.row_count == 1

    def test_result_with_explanation(self):
        sql = "SELECT 42 AS answer"
        explanation = "The answer to life, the universe, and everything."
        llm = MockLLMClient([_sql_response(sql, explanation)])
        with OmegaAgent("sqlite:///:memory:", llm) as agent:
            result = agent.chat("What is 42?")
        assert explanation in result.explanation

    def test_no_sql_in_response(self):
        llm = MockLLMClient(["I cannot determine what query you need."])
        with OmegaAgent("sqlite:///:memory:", llm) as agent:
            result = agent.chat("Tell me something")
        assert result.success
        assert result.sql is None
        assert result.row_count == 0
        assert "cannot" in result.explanation.lower()


class TestSafetyEnforcement:
    def test_drop_blocked_in_safe_mode(self):
        llm = MockLLMClient([_sql_response("DROP TABLE products")])
        with OmegaAgent("sqlite:///:memory:", llm, safety_mode=SafetyMode.SAFE) as agent:
            result = agent.chat("Delete the products table")
        assert not result.success
        assert "Safety violation" in result.error

    def test_delete_without_where_blocked(self):
        llm = MockLLMClient([_sql_response("DELETE FROM products")])
        with OmegaAgent("sqlite:///:memory:", llm, safety_mode=SafetyMode.SAFE) as agent:
            result = agent.chat("Wipe products")
        assert not result.success
        assert "Safety violation" in result.error

    def test_insert_blocked_in_read_only(self):
        llm = MockLLMClient([_sql_response("INSERT INTO products VALUES (3,'X',1.0)")])
        with OmegaAgent("sqlite:///:memory:", llm, safety_mode=SafetyMode.READ_ONLY) as agent:
            result = agent.chat("Add a product")
        assert not result.success
        assert "Safety violation" in result.error

    def test_select_allowed_in_read_only(self):
        llm = MockLLMClient([_sql_response("SELECT 1 AS ok")])
        with OmegaAgent("sqlite:///:memory:", llm, safety_mode=SafetyMode.READ_ONLY) as agent:
            result = agent.chat("Give me a test query")
        assert result.success


class TestConversationHistory:
    def test_history_grows_with_turns(self):
        responses = [_sql_response("SELECT 1"), _sql_response("SELECT 2")]
        llm = MockLLMClient(responses)
        with OmegaAgent("sqlite:///:memory:", llm, max_history=10) as agent:
            agent.chat("first")
            agent.chat("second")
            # Each turn adds 2 messages (user + assistant).
            assert len(agent._history) == 4

    def test_history_trimmed_to_max_history(self):
        responses = [_sql_response(f"SELECT {i}") for i in range(5)]
        llm = MockLLMClient(responses)
        with OmegaAgent("sqlite:///:memory:", llm, max_history=2) as agent:
            for i in range(5):
                agent.chat(f"query {i}")
            # max_history=2 means at most 4 messages kept.
            assert len(agent._history) <= 4

    def test_reset_clears_history(self):
        llm = MockLLMClient([_sql_response("SELECT 1"), _sql_response("SELECT 2")])
        with OmegaAgent("sqlite:///:memory:", llm) as agent:
            agent.chat("first")
            agent.reset()
            assert len(agent._history) == 0


class TestDisplayMethod:
    def test_display_success(self):
        sql = "SELECT 1 AS n"
        llm = MockLLMClient([_sql_response(sql, "Just the number one.")])
        with OmegaAgent("sqlite:///:memory:", llm) as agent:
            result = agent.chat("show me one")
            output = agent.display(result)
        assert "1" in output
        assert "Just the number one." in output

    def test_display_error(self):
        llm = MockLLMClient([_sql_response("DROP TABLE users")])
        with OmegaAgent("sqlite:///:memory:", llm, safety_mode=SafetyMode.SAFE) as agent:
            result = agent.chat("drop")
            output = agent.display(result)
        assert "Error" in output


class TestSchemaAccess:
    def test_agent_exposes_schema(self):
        llm = MockLLMClient([])
        with OmegaAgent("sqlite:///:memory:", llm) as agent:
            schema = agent.schema
        assert schema is not None
        assert schema.dialect == "sqlite"
