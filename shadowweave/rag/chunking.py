"""Split documents into overlapping character chunks."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class Chunk:
    """One contiguous slice of a source document."""

    doc_id: str
    chunk_id: str
    index: int
    text: str
    start: int
    end: int


def chunk_text(
    text: str,
    *,
    doc_id: str,
    size: int = 400,
    overlap: int = 80,
) -> list[Chunk]:
    """Split ``text`` into overlapping windows.

    Empty or whitespace-only input yields no chunks. ``overlap`` is clamped
    so it is always smaller than ``size``.
    """
    cleaned = text.replace("\r\n", "\n").strip()
    if not cleaned:
        return []
    size = max(32, size)
    overlap = max(0, min(overlap, size - 1))
    step = size - overlap
    chunks: list[Chunk] = []
    start = 0
    index = 0
    length = len(cleaned)
    while start < length:
        end = min(length, start + size)
        piece = cleaned[start:end].strip()
        if piece:
            chunks.append(
                Chunk(
                    doc_id=doc_id,
                    chunk_id=f"{doc_id}:{index}",
                    index=index,
                    text=piece,
                    start=start,
                    end=end,
                )
            )
            index += 1
        if end >= length:
            break
        start += step
    return chunks
