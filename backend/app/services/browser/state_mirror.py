"""Read-only SQLite mirror of a dashboard that keeps its data in memory.

Such a dashboard exports its current rows as JSON (``{table: [row, ...]}``). The rows are copied into a private
in-memory SQLite database so the approved verification queries and the table hashes work as for a real database.
"""
from __future__ import annotations

import re

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.pool import StaticPool

_IDENTIFIER = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


def build_mirror(state: dict, tables: dict[str, list[str]]) -> Engine:
    """``tables`` (from the dashboard config) fixes the schema, so empty tables still exist."""
    engine = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
    with engine.begin() as connection:
        for table, columns in tables.items():
            if not all(_IDENTIFIER.match(name) for name in [table, *columns]):
                raise ValueError(f"invalid table or column name in state_tables for {table!r}")
            rows = state.get(table)
            if not isinstance(rows, list):
                raise ValueError(f"dashboard state export has no list for table {table!r}")
            names = ", ".join(f'"{c}"' for c in columns)
            connection.execute(text(f'CREATE TABLE "{table}" ({names})'))
            for row in rows:
                missing = [c for c in columns if c not in row]
                if missing:
                    raise ValueError(f"dashboard state export for {table!r} is missing columns {missing}")
                holes = ", ".join(f":{c}" for c in columns)
                connection.execute(text(f'INSERT INTO "{table}" ({names}) VALUES ({holes})'),
                                   {c: row[c] for c in columns})
    return engine


def fetch_mirror(url: str, tables: dict[str, list[str]]) -> Engine:
    import httpx

    try:
        response = httpx.get(url, timeout=30, trust_env=False)
        response.raise_for_status()
        state = response.json()
    except (httpx.HTTPError, ValueError) as exc:
        raise RuntimeError(f"could not read dashboard state from {url}: {exc}") from exc
    return build_mirror(state, tables)
