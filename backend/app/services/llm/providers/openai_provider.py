"""OpenAI-compatible provider. Key from OPENAI_API_KEY only."""
from __future__ import annotations

import base64

from .base import ProviderResult


def _recover_failed_generation(exc: Exception) -> str | None:
    """Return the JSON the model tried to emit when Groq answers 400 tool_use_failed, else None."""
    import json
    body = getattr(exc, "body", None)
    err = body.get("error", body) if isinstance(body, dict) else {}
    if err.get("code") != "tool_use_failed" or not err.get("failed_generation"):
        return None
    try:
        fg = json.loads(err["failed_generation"])
        args = fg.get("arguments", fg)
        return json.dumps(args) if isinstance(args, dict) else args
    except (ValueError, AttributeError):
        return None


class OpenAIProvider:
    name = "openai"

    def __init__(self, api_key: str | None, base_url: str | None = None):
        if not api_key:
            raise RuntimeError("OPENAI_API_KEY is not set (LLM_PROVIDER=openai)")
        import openai
        self.client = openai.OpenAI(api_key=api_key, base_url=base_url)

    def complete(self, *, system, messages, model, temperature, max_tokens, images=None) -> ProviderResult:
        msgs = [{"role": "system", "content": system}] + [dict(m) for m in messages]
        if images and len(msgs) > 1:
            parts = [{"type": "image_url", "image_url": {"url": "data:image/png;base64," + base64.b64encode(i).decode()}}
                     for i in images]
            msgs[-1] = {"role": msgs[-1]["role"], "content": parts + [{"type": "text", "text": msgs[-1]["content"]}]}
        try:
            r = self.client.chat.completions.create(model=model, messages=msgs, temperature=temperature,
                                                    max_tokens=max_tokens)
        except Exception as exc:
            recovered = _recover_failed_generation(exc)
            if recovered is None:
                raise
            # Groq rejects some gpt-oss replies that are valid JSON wrapped as a pseudo tool call
            # (400 tool_use_failed). The rejected text is still the model's own output: use it.
            # No usage is reported for such a call, so tokens are left None (-> flagged as estimated).
            return ProviderResult(text=recovered, model_version=model)
        u = r.usage
        return ProviderResult(text=r.choices[0].message.content or "",
                              input_tokens=getattr(u, "prompt_tokens", None),
                              output_tokens=getattr(u, "completion_tokens", None),
                              model_version=getattr(r, "model", None))
