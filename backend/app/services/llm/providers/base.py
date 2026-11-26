from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


@dataclass
class ProviderResult:
    text: str
    input_tokens: int | None = None     # None => provider gave no usage; client will estimate and flag it
    output_tokens: int | None = None
    model_version: str | None = None


class LLMProvider(Protocol):
    name: str

    def complete(self, *, system: str, messages: list[dict], model: str, temperature: float,
                 max_tokens: int, images: list[bytes] | None = None) -> ProviderResult: ...
