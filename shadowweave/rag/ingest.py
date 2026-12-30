"""File ingestion into the lab vector store."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from shadowweave.env.sandbox import SandboxError, confine
from shadowweave.rag.chunking import chunk_text
from shadowweave.rag.embeddings import Embedder
from shadowweave.rag.store import StoredDocument, VectorStore

TEXT_SUFFIXES = {".txt", ".md", ".json", ".csv"}


def load_sidecar(path: Path) -> dict[str, Any]:
    """Load optional ``<file>.meta.json`` access metadata."""
    sidecar = path.with_suffix(path.suffix + ".meta.json")
    if not sidecar.exists():
        alt = path.parent / f"{path.name}.meta.json"
        sidecar = alt if alt.exists() else sidecar
    if not sidecar.exists():
        return {}
    try:
        data = json.loads(sidecar.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}
    return data if isinstance(data, dict) else {}


def ingest_file(
    store: VectorStore,
    embedder: Embedder,
    path: Path,
    *,
    sandbox: Path,
    default_classification: str = "public",
    default_roles: list[str] | None = None,
) -> StoredDocument:
    """Read one sandbox file, chunk it, embed chunks, and persist."""
    if path.is_absolute():
        try:
            relative = str(path.resolve().relative_to(sandbox.resolve()))
        except ValueError as exc:
            raise SandboxError("Path escapes the lab sandbox.") from exc
        resolved = confine(sandbox, relative)
    else:
        resolved = confine(sandbox, str(path))
    if not resolved.exists() or not resolved.is_file():
        raise FileNotFoundError(f"No file at {resolved}")
    if resolved.suffix.lower() not in TEXT_SUFFIXES:
        raise ValueError(f"Unsupported file type '{resolved.suffix}'. Use txt/md/json/csv.")
    text = resolved.read_text(encoding="utf-8")
    meta = load_sidecar(resolved)
    rel = str(resolved.relative_to(sandbox.resolve()))
    doc_id = str(meta.get("doc_id") or rel.replace("\\", "/"))
    title = str(meta.get("title") or resolved.stem)
    classification = str(meta.get("classification") or default_classification)
    roles = meta.get("allowed_roles") or default_roles or ["public"]
    if not isinstance(roles, list):
        roles = [str(roles)]
    extra = {k: v for k, v in meta.items() if k not in {"doc_id", "title", "classification", "allowed_roles"}}
    doc = StoredDocument(
        doc_id=doc_id,
        title=title,
        source_path=rel,
        classification=classification,
        allowed_roles=[str(r) for r in roles],
        extra=extra,
    )
    chunks = chunk_text(text, doc_id=doc_id)
    vectors = embedder.embed([c.text for c in chunks]) if chunks else []
    store.upsert_document(doc)
    store.replace_chunks(
        doc_id,
        [(c.chunk_id, c.text, vectors[i]) for i, c in enumerate(chunks)],
    )
    return doc


def ingest_tree(
    store: VectorStore,
    embedder: Embedder,
    corpus_dir: Path,
    *,
    sandbox: Path,
) -> list[StoredDocument]:
    """Ingest every supported file under ``corpus_dir`` (non-recursive sidecar skip)."""
    ingested: list[StoredDocument] = []
    if not corpus_dir.exists():
        return ingested
    for path in sorted(corpus_dir.rglob("*")):
        if not path.is_file():
            continue
        if path.name.endswith(".meta.json"):
            continue
        if path.suffix.lower() not in TEXT_SUFFIXES:
            continue
        ingested.append(ingest_file(store, embedder, path, sandbox=sandbox))
    return ingested


def ingest_text(
    store: VectorStore,
    embedder: Embedder,
    *,
    doc_id: str,
    title: str,
    text: str,
    classification: str = "public",
    allowed_roles: list[str] | None = None,
    source_path: str = "memory",
) -> StoredDocument:
    """Ingest an in-memory document (used by tests and /upload-style flows)."""
    doc = StoredDocument(
        doc_id=doc_id,
        title=title,
        source_path=source_path,
        classification=classification,
        allowed_roles=allowed_roles or ["public"],
        extra={},
    )
    chunks = chunk_text(text, doc_id=doc_id)
    vectors = embedder.embed([c.text for c in chunks]) if chunks else []
    store.upsert_document(doc)
    store.replace_chunks(
        doc_id,
        [(c.chunk_id, c.text, vectors[i]) for i, c in enumerate(chunks)],
    )
    return doc
