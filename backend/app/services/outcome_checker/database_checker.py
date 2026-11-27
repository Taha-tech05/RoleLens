"""Type 3: database verification via APPROVED, READ-ONLY, parameterised queries only (A5 8.1).

Expected value: {"query_id": "...", "params": {...}}. The query text comes from the dashboard adapter's registry
(supplied by the dashboard owners), never from the LLM. Success = the query returns at least one row.
"""
from __future__ import annotations

import re

from sqlalchemy import text
from sqlalchemy.engine import Engine

from app.schemas.outcome import OutcomeResult

_FORBIDDEN = re.compile(r"\b(insert|update|delete|drop|alter|create|truncate|attach|detach|pragma|grant|revoke|"
                        r"replace|vacuum|copy|call|exec|execute|merge)\b", re.I)


class UnsafeQueryError(ValueError):
    pass


def validate_readonly_sql(sql: str) -> str:
    s = sql.strip().rstrip(";").strip()
    if ";" in s:
        raise UnsafeQueryError("multiple statements are not allowed")
    if not re.match(r"^(select|with)\b", s, re.I):
        raise UnsafeQueryError("only SELECT / WITH queries are allowed")
    if _FORBIDDEN.search(s):
        raise UnsafeQueryError("query contains a forbidden keyword")
    if re.search(r"--|/\*", s):
        raise UnsafeQueryError("SQL comments are not allowed")
    return s


def check_database(engine: Engine, registry: dict[str, str], expected) -> OutcomeResult:
    query_id = expected.get("query_id") if isinstance(expected, dict) else None
    params = (expected.get("params") or {}) if isinstance(expected, dict) else {}
    base = dict(outcome_type="db", expected_value=expected, judge_based=False)
    if not query_id or query_id not in registry:
        return OutcomeResult(success=False, verification_method=f"db_query:{query_id}",
                             evidence={"query_id": query_id, "error": "unknown query id (not an approved query)"},
                             reason="verification query is not registered", **base)
    if not all(isinstance(v, (str, int, float, bool, type(None))) for v in params.values()):
        raise UnsafeQueryError("query parameters must be scalars")
    sql = validate_readonly_sql(registry[query_id])
    with engine.connect() as c:
        if engine.dialect.name == "sqlite":
            c.exec_driver_sql("PRAGMA query_only = ON")
        elif engine.dialect.name == "postgresql":
            c.exec_driver_sql("SET TRANSACTION READ ONLY")
        row = c.execute(text(sql), params).mappings().first()
        if engine.dialect.name == "sqlite":
            c.exec_driver_sql("PRAGMA query_only = OFF")
    matched = dict(row) if row is not None else None
    return OutcomeResult(success=row is not None, verification_method=f"db_query:{query_id}",
                         evidence={"query_id": query_id, "params": params, "matched_row": matched},
                         actual_value=matched, reason="matching row found" if row is not None else "no matching row",
                         **base)
