"""Shared pytest fixtures."""

from __future__ import annotations

import pytest
import sqlalchemy as sa


@pytest.fixture(scope="session")
def sqlite_engine():
    """In-memory SQLite engine with a small sample schema."""
    engine = sa.create_engine("sqlite:///:memory:")
    with engine.connect() as conn:
        conn.execute(sa.text("""
            CREATE TABLE departments (
                id   INTEGER PRIMARY KEY,
                name TEXT NOT NULL
            )
        """))
        conn.execute(sa.text("""
            CREATE TABLE employees (
                id            INTEGER PRIMARY KEY,
                name          TEXT    NOT NULL,
                department_id INTEGER REFERENCES departments(id),
                salary        REAL    NOT NULL
            )
        """))
        conn.execute(sa.text("INSERT INTO departments VALUES (1, 'Engineering'), (2, 'Marketing')"))
        conn.execute(sa.text("""
            INSERT INTO employees VALUES
                (1, 'Alice', 1, 120000),
                (2, 'Bob',   1,  95000),
                (3, 'Carol', 2,  80000)
        """))
        conn.commit()
    yield engine
    engine.dispose()


@pytest.fixture(scope="session")
def sqlite_url():
    return "sqlite:///:memory:"
