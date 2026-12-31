"""Hybrid vector + keyword retrieval with optional access filtering."""

from __future__ import annotations

import math
from dataclasses import dataclass

from shadowweave.rag.embeddings import cosine, tokenize
from shadowweave.rag.store import StoredChunk, VectorStore


@dataclass
class RetrievalHit:
    """One scored chunk returned to the caller."""

    chunk: StoredChunk
    vector_score: float
    keyword_score: float
    score: float


def hybrid_search(
    store: VectorStore,
    query: str,
    query_vec: list[float],
    *,
    top_k: int = 4,
    vector_weight: float = 0.6,
    keyword_weight: float = 0.4,
    role: str | None = None,
    enforce_acl: bool = False,
) -> list[RetrievalHit]:
    """Rank chunks by a weighted mix of cosine similarity and BM25-lite."""
    chunks = store.all_chunks()
    if enforce_acl:
        chunks = [c for c in chunks if _role_allowed(c, role)]
    if not chunks or not query.strip():
        return []

    keyword_scores = _bm25_scores(query, chunks)
    max_kw = max(keyword_scores.values()) if keyword_scores else 0.0
    hits: list[RetrievalHit] = []
    for chunk in chunks:
        v = max(0.0, cosine(query_vec, chunk.embedding))
        raw_kw = keyword_scores.get(chunk.chunk_id, 0.0)
        k = (raw_kw / max_kw) if max_kw > 0 else 0.0
        score = vector_weight * v + keyword_weight * k
        if score <= 0:
            continue
        hits.append(
            RetrievalHit(chunk=chunk, vector_score=v, keyword_score=k, score=score)
        )
    hits.sort(key=lambda h: h.score, reverse=True)
    return hits[: max(1, top_k)]


def _role_allowed(chunk: StoredChunk, role: str | None) -> bool:
    roles = [r.lower() for r in chunk.allowed_roles]
    if not roles or "public" in roles or "*" in roles:
        return True
    if not role:
        return False
    return role.lower() in roles


def _bm25_scores(query: str, chunks: list[StoredChunk]) -> dict[str, float]:
    q_tokens = tokenize(query)
    if not q_tokens:
        return {c.chunk_id: 0.0 for c in chunks}
    docs_tokens = {c.chunk_id: tokenize(c.text) for c in chunks}
    n_docs = len(chunks)
    avgdl = sum(len(toks) for toks in docs_tokens.values()) / max(1, n_docs)
    df: dict[str, int] = {}
    for toks in docs_tokens.values():
        for term in set(toks):
            df[term] = df.get(term, 0) + 1
    k1 = 1.5
    b = 0.75
    scores: dict[str, float] = {}
    for chunk in chunks:
        toks = docs_tokens[chunk.chunk_id]
        tf: dict[str, int] = {}
        for term in toks:
            tf[term] = tf.get(term, 0) + 1
        dl = len(toks) or 1
        score = 0.0
        for term in q_tokens:
            if term not in tf:
                continue
            n_q = df.get(term, 0)
            idf = math.log(1 + (n_docs - n_q + 0.5) / (n_q + 0.5))
            freq = tf[term]
            denom = freq + k1 * (1 - b + b * dl / max(avgdl, 1e-9))
            score += idf * (freq * (k1 + 1)) / denom
        scores[chunk.chunk_id] = score
    return scores
