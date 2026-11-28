"""Deterministic local embeddings for Assignment 3.

Groq exposes ``nomic-embed-text-v1.5`` (768 dims), but using it would require either
extending the shared chat-only ``LLMClient`` or a parallel model-call path. For A3 the
KB is small and hand-written, so a deterministic hashing embedder is used instead.
Nomic is documented as the A4 upgrade; the 768-dim shape is kept compatible.
"""
from __future__ import annotations

import hashlib
import math
import os
import re
from collections import Counter
from typing import Protocol

DEFAULT_EMBEDDING_DIM = 768
_TOKEN_RE = re.compile(r"[a-z0-9]+")


class Embedder(Protocol):
    model: str
    dim: int

    def embed(self, texts: list[str]) -> list[list[float]]: ...

    def embed_one(self, text: str) -> list[float]: ...


def _tokens(text: str) -> list[str]:
    words = _TOKEN_RE.findall(text.lower())
    bigrams = [f"{a}_{b}" for a, b in zip(words, words[1:])]
    return words + bigrams


class HashingEmbedder:
    """Signed feature hashing over unigrams and bigrams, L2-normalised."""

    def __init__(self, dim: int = DEFAULT_EMBEDDING_DIM):
        if dim <= 0:
            raise ValueError("embedding dimension must be positive")
        self.dim = dim
        self.model = f"hash-{dim}"

    def embed_one(self, text: str) -> list[float]:
        vector = [0.0] * self.dim
        for token, count in Counter(_tokens(text)).items():
            digest = hashlib.blake2b(token.encode("utf-8"), digest_size=9).digest()
            index = int.from_bytes(digest[:8], "big") % self.dim
            sign = 1.0 if digest[8] & 1 else -1.0
            vector[index] += sign * (1.0 + math.log(count))
        norm = math.sqrt(sum(value * value for value in vector))
        if norm:
            vector = [value / norm for value in vector]
        return vector

    def embed(self, texts: list[str]) -> list[list[float]]:
        return [self.embed_one(text) for text in texts]


class FixedEmbedder:
    """Test double: returns exactly the vectors supplied for known texts."""

    def __init__(self, vectors: dict[str, list[float]], dim: int | None = None):
        if not vectors:
            raise ValueError("FixedEmbedder needs at least one vector")
        self.vectors = {key: [float(x) for x in value] for key, value in vectors.items()}
        first = next(iter(self.vectors.values()))
        self.dim = dim if dim is not None else len(first)
        for key, value in self.vectors.items():
            if len(value) != self.dim:
                raise ValueError(f"vector for {key!r} has {len(value)} dims, expected {self.dim}")
        self.model = "fixed"

    def embed_one(self, text: str) -> list[float]:
        if text not in self.vectors:
            raise KeyError(f"no fixed vector for {text!r}")
        return list(self.vectors[text])

    def embed(self, texts: list[str]) -> list[list[float]]:
        return [self.embed_one(text) for text in texts]


def get_embedder(name: str | None = None) -> Embedder:
    provider = (name or os.environ.get("UX_EMBEDDING_PROVIDER", "hash")).strip().lower()
    if provider == "hash":
        dim = int(os.environ.get("UX_EMBEDDING_DIM", str(DEFAULT_EMBEDDING_DIM)))
        return HashingEmbedder(dim=dim)
    raise ValueError(
        f"embedding provider {provider!r} is not enabled for Assignment 3; "
        "only the deterministic hash embedder is supported. Nomic is the A4 upgrade."
    )
