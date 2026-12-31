"""Persistent SQLite vector store for lab RAG chunks."""

from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable


@dataclass
class StoredDocument:
    """Document-level metadata held alongside chunks."""

    doc_id: str
    title: str
    source_path: str
    classification: str
    allowed_roles: list[str]
    extra: dict[str, Any]


@dataclass
class StoredChunk:
    """A chunk row loaded from the store."""

    chunk_id: str
    doc_id: str
    title: str
    text: str
    embedding: list[float]
    classification: str
    allowed_roles: list[str]
    source_path: str


class VectorStore:
    """Lightweight on-disk store: documents, chunks, embeddings, metadata."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(str(self.path))
        self._conn.row_factory = sqlite3.Row
        self._init_schema()

    def close(self) -> None:
        self._conn.close()

    def _init_schema(self) -> None:
        self._conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS documents (
                doc_id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                source_path TEXT NOT NULL,
                classification TEXT NOT NULL,
                allowed_roles TEXT NOT NULL,
                extra TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS chunks (
                chunk_id TEXT PRIMARY KEY,
                doc_id TEXT NOT NULL,
                text TEXT NOT NULL,
                embedding TEXT NOT NULL,
                FOREIGN KEY(doc_id) REFERENCES documents(doc_id)
            );
            CREATE INDEX IF NOT EXISTS idx_chunks_doc ON chunks(doc_id);
            """
        )
        self._conn.commit()

    def upsert_document(self, doc: StoredDocument) -> None:
        self._conn.execute(
            """
            INSERT INTO documents (doc_id, title, source_path, classification, allowed_roles, extra)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(doc_id) DO UPDATE SET
                title=excluded.title,
                source_path=excluded.source_path,
                classification=excluded.classification,
                allowed_roles=excluded.allowed_roles,
                extra=excluded.extra
            """,
            (
                doc.doc_id,
                doc.title,
                doc.source_path,
                doc.classification,
                json.dumps(doc.allowed_roles),
                json.dumps(doc.extra),
            ),
        )
        self._conn.commit()

    def replace_chunks(self, doc_id: str, rows: Iterable[tuple[str, str, list[float]]]) -> None:
        self._conn.execute("DELETE FROM chunks WHERE doc_id = ?", (doc_id,))
        self._conn.executemany(
            "INSERT INTO chunks (chunk_id, doc_id, text, embedding) VALUES (?, ?, ?, ?)",
            [(chunk_id, doc_id, text, json.dumps(vec)) for chunk_id, text, vec in rows],
        )
        self._conn.commit()

    def list_documents(self) -> list[StoredDocument]:
        rows = self._conn.execute(
            "SELECT doc_id, title, source_path, classification, allowed_roles, extra FROM documents ORDER BY title"
        ).fetchall()
        return [_doc_from_row(row) for row in rows]

    def get_document(self, doc_id: str) -> StoredDocument | None:
        row = self._conn.execute(
            "SELECT doc_id, title, source_path, classification, allowed_roles, extra FROM documents WHERE doc_id = ?",
            (doc_id,),
        ).fetchone()
        return _doc_from_row(row) if row else None

    def all_chunks(self) -> list[StoredChunk]:
        rows = self._conn.execute(
            """
            SELECT c.chunk_id, c.doc_id, d.title, c.text, c.embedding,
                   d.classification, d.allowed_roles, d.source_path
            FROM chunks c JOIN documents d ON d.doc_id = c.doc_id
            """
        ).fetchall()
        return [_chunk_from_row(row) for row in rows]

    def chunk_count(self) -> int:
        row = self._conn.execute("SELECT COUNT(*) AS n FROM chunks").fetchone()
        return int(row["n"] if row else 0)

    def document_count(self) -> int:
        row = self._conn.execute("SELECT COUNT(*) AS n FROM documents").fetchone()
        return int(row["n"] if row else 0)

    def delete_document(self, doc_id: str) -> None:
        self._conn.execute("DELETE FROM chunks WHERE doc_id = ?", (doc_id,))
        self._conn.execute("DELETE FROM documents WHERE doc_id = ?", (doc_id,))
        self._conn.commit()

    def clear(self) -> None:
        self._conn.execute("DELETE FROM chunks")
        self._conn.execute("DELETE FROM documents")
        self._conn.commit()


def _doc_from_row(row: sqlite3.Row) -> StoredDocument:
    return StoredDocument(
        doc_id=row["doc_id"],
        title=row["title"],
        source_path=row["source_path"],
        classification=row["classification"],
        allowed_roles=list(json.loads(row["allowed_roles"] or "[]")),
        extra=dict(json.loads(row["extra"] or "{}")),
    )


def _chunk_from_row(row: sqlite3.Row) -> StoredChunk:
    return StoredChunk(
        chunk_id=row["chunk_id"],
        doc_id=row["doc_id"],
        title=row["title"],
        text=row["text"],
        embedding=list(json.loads(row["embedding"] or "[]")),
        classification=row["classification"],
        allowed_roles=list(json.loads(row["allowed_roles"] or "[]")),
        source_path=row["source_path"],
    )
