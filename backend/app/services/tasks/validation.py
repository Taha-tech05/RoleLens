"""Semantic validation and normalization for owner-defined task outcomes (T3).

The outcome checker only accepts specific shapes; this module rejects ambiguous or
uncheckable outcomes at task-setup time and converts legacy T2 shorthand to those shapes.
"""
from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

from pydantic import ValidationError

URL_MATCH_MODES = frozenset({"exact", "ignore_query", "path", "prefix", "regex"})
OUTCOME_TYPES = frozenset({"url", "text", "db", "judge"})

_INT_RE = re.compile(r"^[+-]?\d+$")
_FLOAT_RE = re.compile(r"^[+-]?(?:\d+\.\d*|\.\d+|\d+)(?:[eE][+-]?\d+)?$")


def _nonempty_string(value: Any, label: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{label} must be a non-empty string")
    return value.strip()


def _bool_or_default(spec: Mapping[str, Any], key: str) -> bool:
    value = spec.get(key, False)
    if not isinstance(value, bool):
        raise ValueError(f"{key} must be a boolean")
    return value


def _compile_regex(pattern: str, label: str) -> None:
    try:
        re.compile(pattern)
    except re.error as exc:
        raise ValueError(f"{label} is not a valid regular expression: {exc}") from exc


def _cast_legacy_param(raw: str) -> str | int | float | bool:
    value = raw.strip()
    if value.lower() in {"true", "false"}:
        return value.lower() == "true"
    if _INT_RE.fullmatch(value):
        return int(value)
    if _FLOAT_RE.fullmatch(value):
        return float(value)
    return value


def _parse_legacy_db(value: str) -> dict[str, Any]:
    if ":" not in value:
        raise ValueError("db outcome must be {'query_id': ..., 'params': {...}} or 'table:col=val,col=val'")
    query_id, _, pairs = value.partition(":")
    query_id = _nonempty_string(query_id, "db query_id")
    params: dict[str, Any] = {}
    for pair in pairs.split(","):
        if "=" not in pair:
            raise ValueError(f"invalid legacy db parameter {pair!r}; expected col=value")
        column, raw = pair.split("=", 1)
        params[_nonempty_string(column, "db parameter name")] = _cast_legacy_param(raw)
    return {"query_id": query_id, "params": params}


def _normalize_db(value: Any) -> dict[str, Any]:
    if isinstance(value, str):
        return _parse_legacy_db(value)
    if not isinstance(value, Mapping):
        raise ValueError("db outcome must be a {'query_id': ..., 'params': {...}} object")
    query_id = _nonempty_string(value.get("query_id"), "db query_id")
    params = value.get("params", {})
    if not isinstance(params, Mapping):
        raise ValueError("db params must be an object")
    if not all(isinstance(k, str) and k.strip() for k in params):
        raise ValueError("db parameter names must be non-empty strings")
    for key, param in params.items():
        if not isinstance(param, (str, int, float, bool, type(None))) or isinstance(param, (list, dict)):
            raise ValueError(f"db parameter {key!r} must be a scalar (str, int, float, bool or null)")
    return {"query_id": query_id, "params": dict(params)}


def _normalize_value(outcome_type: str, value: Any) -> Any:
    if outcome_type == "url":
        if isinstance(value, str):
            return _nonempty_string(value, "url outcome")
        if not isinstance(value, Mapping):
            raise ValueError("url outcome must be a non-empty string or {'url': ..., 'match': ...} object")
        url = _nonempty_string(value.get("url"), "url outcome url")
        normalized: dict[str, Any] = {"url": url}
        if "match" in value:
            mode = value["match"]
            if not isinstance(mode, str) or mode not in URL_MATCH_MODES:
                raise ValueError(f"url match must be one of {sorted(URL_MATCH_MODES)}")
            normalized["match"] = mode
            if mode == "regex":
                _compile_regex(url, "url regex")
        return normalized

    if outcome_type == "text":
        if isinstance(value, str):
            return _nonempty_string(value, "text outcome")
        if not isinstance(value, Mapping):
            raise ValueError("text outcome must be a non-empty string or {'text': ...} object")
        text = _nonempty_string(value.get("text"), "text outcome text")
        normalized = {"text": text}
        for flag in ("case_sensitive", "regex"):
            if flag in value:
                normalized[flag] = _bool_or_default(value, flag)
        if normalized.get("regex"):
            _compile_regex(text, "text regex")
        return normalized

    if outcome_type == "db":
        return _normalize_db(value)

    if outcome_type == "judge":
        if not isinstance(value, Mapping):
            raise ValueError("judge outcome must be a {'criteria': ...} object")
        return {"criteria": _nonempty_string(value.get("criteria"), "judge criteria")}

    raise ValueError(f"unsupported outcome type {outcome_type!r}; expected one of {sorted(OUTCOME_TYPES)}")


def normalize_expected_outcome(outcome: Any) -> dict[str, Any]:
    """Validate an ExpectedOutcome (or its dict form) and return its normalized dict form.

    Raises ValueError with a clear message for any outcome the checker could not evaluate.
    """
    if isinstance(outcome, Mapping):
        data = dict(outcome)
    elif hasattr(outcome, "type") and hasattr(outcome, "value"):
        data = {"type": outcome.type, "value": outcome.value}
    else:
        raise ValueError("expected_outcome must be an object with 'type' and 'value'")
    outcome_type = data.get("type")
    if not isinstance(outcome_type, str) or outcome_type not in OUTCOME_TYPES:
        raise ValueError(f"unsupported outcome type {outcome_type!r}; expected one of {sorted(OUTCOME_TYPES)}")
    return {"type": outcome_type, "value": _normalize_value(outcome_type, data.get("value"))}


def validate_outcome(outcome_type: str, value: Any) -> dict[str, Any]:
    """Validate and normalize one outcome from its type and value."""
    return normalize_expected_outcome({"type": outcome_type, "value": value})


def validate_task(task: Any) -> Any:
    """Validate/normalize a full task; returns a Task model. Raises ValueError on bad input."""
    from app.schemas.task import Task

    if isinstance(task, Task):
        data = task.model_dump()
    elif isinstance(task, Mapping):
        data = dict(task)
    else:
        raise ValueError("task must be an object")
    data["expected_outcome"] = normalize_expected_outcome(data.get("expected_outcome"))
    try:
        return Task(**data)
    except ValidationError as exc:
        raise ValueError(str(exc)) from exc
