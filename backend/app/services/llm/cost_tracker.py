"""Configurable pricing. Prices come from a JSON file (never hardcoded in code)."""
from __future__ import annotations

import json
from pathlib import Path


class CostTracker:
    def __init__(self, pricing_file: str | Path | None = None, pricing: dict | None = None):
        self.pricing: dict = pricing if pricing is not None else {}
        self.source = "inline"
        if pricing is None and pricing_file and Path(pricing_file).exists():
            self.pricing = json.loads(Path(pricing_file).read_text(encoding="utf-8"))
            self.source = Path(pricing_file).name   # file name only: cost_basis is a VARCHAR(64) column

    def estimate(self, model: str, input_tokens: int | None, output_tokens: int | None) -> tuple[float | None, str]:
        """Return (cost_usd | None, basis). None when the model has no configured price."""
        p = self.pricing.get(model)
        if not p or input_tokens is None or output_tokens is None:
            return None, "unknown_price"
        cost = (input_tokens * p["input_per_mtok"] + output_tokens * p["output_per_mtok"]) / 1_000_000
        return cost, f"pricing:{self.source}"
