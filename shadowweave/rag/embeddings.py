"""Embedding backends: local LLM server, with a deterministic offline fallback."""

from __future__ import annotations

import hashlib
import math
import re
from typing import Protocol

from shadowweave.llm.local import LLMError, LocalLLMClient

TOKEN_RE = re.compile(r"[a-z0-9]+")
HASH_DIM = 64
HASH_FALLBACK_WARNING = (
    "WARNING: retrieval is not semantic. The lab is using local hash embeddings "
    "because a live embedding model was unavailable. Load an embedding model in "
    "LM Studio or Ollama and set SHADOWWEAVE_EMBED_MODEL (or OLLAMA_EMBED_MODEL / "
    "LM_STUDIO_EMBED_MODEL)."
)


class Embedder(Protocol):
    """Maps texts to dense vectors."""

    name: str

    def embed(self, texts: list[str]) -> list[list[float]]:
        ...


class HashEmbedder:
    """Deterministic bag-of-tokens hashing embedder (offline / fallback)."""

    name = "hash-fallback"

    def __init__(self, dim: int = HASH_DIM) -> None:
        self.dim = dim

    def embed(self, texts: list[str]) -> list[list[float]]:
        return [_hash_vector(text, self.dim) for text in texts]


class LLMEmbedder:
    """Calls the local OpenAI-compatible ``/embeddings`` endpoint."""

    def __init__(self, client: LocalLLMClient) -> None:
        self.client = client
        self.name = f"{client.provider}-embeddings"

    def embed(self, texts: list[str]) -> list[list[float]]:
        return self.client.embed(texts)


class FallbackEmbedder:
    """Try the live server first; fall back to hash embeddings on failure."""

    def __init__(self, primary: Embedder | None, fallback: Embedder | None = None) -> None:
        self.primary = primary
        self.fallback = fallback or HashEmbedder()
        self.name = primary.name if primary is not None else self.fallback.name
        self.last_error: str | None = None
        self.using_fallback = primary is None

    def embed(self, texts: list[str]) -> list[list[float]]:
        if self.primary is not None and not self.using_fallback:
            try:
                vectors = self.primary.embed(texts)
                self.name = self.primary.name
                self.last_error = None
                return vectors
            except (LLMError, OSError, ValueError) as exc:
                self.last_error = str(exc)
                self.using_fallback = True
        self.name = self.fallback.name
        return self.fallback.embed(texts)


def cosine(a: list[float], b: list[float]) -> float:
    """Cosine similarity; returns 0.0 if either vector is empty or zero."""
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = 0.0
    na = 0.0
    nb = 0.0
    for x, y in zip(a, b):
        dot += x * y
        na += x * x
        nb += y * y
    if na <= 0.0 or nb <= 0.0:
        return 0.0
    return dot / math.sqrt(na * nb)


def tokenize(text: str) -> list[str]:
    """Lowercase alphanumeric tokens."""
    return TOKEN_RE.findall(text.lower())


def _hash_vector(text: str, dim: int) -> list[float]:
    vec = [0.0] * dim
    tokens = tokenize(text)
    if not tokens:
        return vec
    for tok in tokens:
        digest = hashlib.sha256(tok.encode("utf-8")).digest()
        idx = int.from_bytes(digest[:2], "little") % dim
        sign = 1.0 if digest[2] % 2 == 0 else -1.0
        vec[idx] += sign
        idx2 = int.from_bytes(digest[3:5], "little") % dim
        vec[idx2] += 0.5 * sign
    norm = math.sqrt(sum(v * v for v in vec))
    if norm > 0:
        vec = [v / norm for v in vec]
    return vec
