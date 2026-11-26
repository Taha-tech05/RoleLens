"""Anthropic provider. Key from ANTHROPIC_API_KEY only. Real usage numbers come from the API response."""
from __future__ import annotations

import base64

from .base import ProviderResult


class AnthropicProvider:
    name = "anthropic"

    def __init__(self, api_key: str | None):
        if not api_key:
            raise RuntimeError("ANTHROPIC_API_KEY is not set (LLM_PROVIDER=anthropic)")
        import anthropic
        self.client = anthropic.Anthropic(api_key=api_key)

    def complete(self, *, system, messages, model, temperature, max_tokens, images=None) -> ProviderResult:
        msgs = [dict(m) for m in messages]
        if images and msgs:
            blocks = [{"type": "image", "source": {"type": "base64", "media_type": "image/png",
                                                   "data": base64.b64encode(i).decode()}} for i in images]
            last = msgs[-1]
            msgs[-1] = {"role": last["role"], "content": blocks + [{"type": "text", "text": last["content"]}]}
        r = self.client.messages.create(model=model, system=system, messages=msgs,
                                        temperature=temperature, max_tokens=max_tokens)
        text = "".join(b.text for b in r.content if getattr(b, "type", "") == "text")
        return ProviderResult(text=text, input_tokens=r.usage.input_tokens,
                              output_tokens=r.usage.output_tokens, model_version=getattr(r, "model", None))
