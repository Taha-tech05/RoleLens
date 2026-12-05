"""Shared LLM client (A1). EVERY model call in RoleLens goes through ``LLMClient.complete``.

Each call is logged to ``llm_calls``: model, version, input/output tokens (provider-reported, or a
flagged estimate), cost, latency, timestamp, run id, component, status and error.
"""
from __future__ import annotations

import hashlib
import time
from dataclasses import dataclass

from app.core.config import Settings, get_settings
from app.core.logging import get_logger
from app.database.connection import session_scope
from app.database.models import LLMCall
from app.services.llm.cost_tracker import CostTracker
from app.services.llm.providers.base import LLMProvider

log = get_logger("rolelens.llm")


@dataclass
class LLMResponse:
    text: str
    model: str
    model_version: str | None
    input_tokens: int
    output_tokens: int
    tokens_source: str            # "provider" | "estimated"
    cost_usd: float | None
    latency_ms: float
    call_id: str


MAX_RATE_LIMIT_TRIES = 8


def _is_rate_limit(exc: Exception) -> bool:
    s = f"{type(exc).__name__} {exc}".lower()
    return "ratelimit" in s or "429" in s or "rate limit" in s


def _retry_after_seconds(exc: Exception, try_no: int) -> float:
    """Honour 'try again in 12.3s' / '1m2.5s' hints from the provider, else exponential backoff (capped at 90 s)."""
    import re
    m = re.search(r"try again in (?:(\d+)m)?(?:(\d+(?:\.\d+)?)s)?", str(exc))
    if m and (m.group(1) or m.group(2)):
        return min(120.0, int(m.group(1) or 0) * 60 + float(m.group(2) or 0) + 1.0)
    return min(90.0, 5.0 * 2 ** (try_no - 1))


def estimate_tokens(text: str) -> int:
    """Crude ~4 chars/token estimate; always recorded with tokens_source='estimated'."""
    return max(1, len(text) // 4)


def build_provider(settings: Settings) -> LLMProvider:
    name = settings.llm_provider.lower()
    if name == "mock":
        from app.services.llm.providers.mock import MockProvider
        return MockProvider()
    if name == "anthropic":
        from app.services.llm.providers.anthropic_provider import AnthropicProvider
        return AnthropicProvider(settings.anthropic_api_key)
    if name == "openai":
        from app.services.llm.providers.openai_provider import OpenAIProvider
        return OpenAIProvider(settings.openai_api_key, settings.openai_base_url)
    raise ValueError(f"unknown LLM_PROVIDER {name!r}")


class LLMClient:
    def __init__(self, provider: LLMProvider | None = None, settings: Settings | None = None,
                 cost_tracker: CostTracker | None = None):
        self.settings = settings or get_settings()
        self.provider = provider or build_provider(self.settings)
        self.cost = cost_tracker or CostTracker(self.settings.llm_pricing_file)

    @property
    def model(self) -> str:
        return self.settings.llm_model

    def complete(self, *, system: str, messages: list[dict], component: str, run_id: str | None = None,
                 attempt: int = 1, images: list[bytes] | None = None, max_tokens: int | None = None,
                 prompt_version: str | None = None,
                 temperature: float | None = None) -> LLMResponse:
        temp = self.settings.llm_temperature if temperature is None else temperature
        max_out = max_tokens or self.settings.llm_max_output_tokens
        t0 = time.perf_counter()
        status, error, res = "ok", None, None
        for try_no in range(1, MAX_RATE_LIMIT_TRIES + 1):
            try:
                res = self.provider.complete(system=system, messages=messages, model=self.model, temperature=temp,
                                             max_tokens=max_out, images=images)
                status, error = "ok", None
                break
            except Exception as exc:  # logged, then re-raised
                status, error = "error", f"{type(exc).__name__}: {exc}"[:1000]
                if not _is_rate_limit(exc) or try_no == MAX_RATE_LIMIT_TRIES:
                    break
                wait = _retry_after_seconds(exc, try_no)     # provider rate limit: wait, then retry the SAME request
                log.warning("rate_limited", extra={"component": component, "wait_s": wait, "try": try_no})
                time.sleep(wait)
        latency_ms = (time.perf_counter() - t0) * 1000

        in_tok = out_tok = None
        source = "provider"
        text = ""
        version = self.settings.llm_model_version
        if res is not None:
            text, version = res.text, res.model_version or version
            in_tok, out_tok = res.input_tokens, res.output_tokens
        if in_tok is None or out_tok is None:   # provider gave no usage -> flagged estimate
            source = "estimated"
            in_tok = estimate_tokens(system + "".join(str(m.get("content", "")) for m in messages))
            out_tok = estimate_tokens(text)
        cost, basis = self.cost.estimate(self.model, in_tok, out_tok)

        row = LLMCall(run_id=run_id, attempt=attempt, component=component, provider=self.provider.name,
                      model=self.model, model_version=version,
                      prompt_hash=hashlib.sha256(system.encode()).hexdigest()[:16], prompt_version=prompt_version,
                      input_tokens=in_tok, output_tokens=out_tok,
                      tokens_source=source, cost_usd=cost, cost_basis=basis, latency_ms=latency_ms,
                      status=status, error=error)
        with session_scope() as s:
            s.add(row)
        log.info("llm_call", extra={"component": component, "run_id": run_id, "status": status,
                                    "in": in_tok, "out": out_tok, "latency_ms": round(latency_ms, 1)})
        if res is None:
            raise RuntimeError(f"LLM call failed: {error}")
        return LLMResponse(text=text, model=self.model, model_version=version, input_tokens=in_tok,
                           output_tokens=out_tok, tokens_source=source, cost_usd=cost,
                           latency_ms=latency_ms, call_id=row.call_id)
