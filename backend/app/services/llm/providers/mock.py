"""MOCK provider: development/testing only. It is NOT a language model.

A ``handler(system, messages) -> str`` decides the reply. Token counts are not reported
(so the client records clearly flagged *estimates*).
"""
from __future__ import annotations

import json
from typing import Callable

from .base import ProviderResult

Handler = Callable[[str, list[dict]], str]


def _default_handler(system: str, messages: list[dict]) -> str:
    return json.dumps({"mock": True})


class MockProvider:
    name = "mock"

    def __init__(self, handler: Handler | None = None):
        self.handler: Handler = handler or _default_handler
        self.calls: list[dict] = []

    def complete(self, *, system, messages, model, temperature, max_tokens, images=None) -> ProviderResult:
        self.calls.append({"system": system, "messages": messages, "model": model, "temperature": temperature})
        return ProviderResult(text=self.handler(system, messages), model_version="mock-1")
