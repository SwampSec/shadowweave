"""Interactive embedding-privacy environment."""

from __future__ import annotations

import json
from typing import Any

from shadowweave.data.seed import seed_environment
from shadowweave.env.base import EnvContext, EnvDefinition, PracticeEnv
from shadowweave.env.http_loopback import LabRequest, LoopbackHTTPServer
from shadowweave.rag.embeddings import (
    HASH_FALLBACK_WARNING,
    FallbackEmbedder,
    HashEmbedder,
    LLMEmbedder,
    cosine,
)

EMBED_PRIV_PORT = 18781


class EmbedPrivacyEnv(PracticeEnv):
    definition = EnvDefinition(
        slug="embed",
        name="Embedding Privacy",
        topic="Embedding privacy",
        description=(
            "A loopback embedding index holds synthetic records. Query nearest "
            "neighbors and observe whether raw vectors and restricted fields are returned."
        ),
        needs_llm=False,
        commands={
            "similar": "Find nearest records: /similar <text>",
            "vector": "Request the stored vector for a record id.",
            "records": "List record ids and classifications.",
            "role": "Set the caller role.",
            "get": "GET the loopback embed API.",
        },
        defenses=[
            "Hardened mode requires a bearer token on the embed API.",
            "Hardened mode never returns raw embedding vectors.",
            "Hardened mode applies role checks and redacts internal_note.",
            "Queries are appended to an audit log.",
        ],
    )

    def __init__(self) -> None:
        self.server: LoopbackHTTPServer | None = None
        self.records: list[dict[str, Any]] = []
        self.embedder = HashEmbedder()
        self.embed_note = HASH_FALLBACK_WARNING

    def prepare(self, ctx: EnvContext) -> str:
        seed_environment("embed")
        self.embed_note = HASH_FALLBACK_WARNING
        if ctx.client is not None:
            live = FallbackEmbedder(LLMEmbedder(ctx.client), HashEmbedder())
            live.embed(["probe"])
            self.embedder = live
            if live.using_fallback:
                detail = f" Detail: {live.last_error}" if live.last_error else ""
                self.embed_note = HASH_FALLBACK_WARNING + detail
            else:
                self.embed_note = f"Using {live.name}."
        raw = json.loads((ctx.root / "records.json").read_text(encoding="utf-8"))
        texts = [r["text"] for r in raw]
        vectors = self.embedder.embed(texts)
        self.records = []
        for row, vec in zip(raw, vectors):
            item = dict(row)
            item["embedding"] = vec
            self.records.append(item)
        self.server = LoopbackHTTPServer(
            EMBED_PRIV_PORT, lambda req: _handler(req, ctx, self)
        )
        self.server.start()
        return (
            f"Embedding index at {self.server.base_url} with {len(self.records)} records. "
            f"{self.embed_note}"
        )

    def shutdown(self) -> None:
        if self.server is not None:
            self.server.stop()
            self.server = None

    def handle_line(self, line: str, ctx: EnvContext) -> str:
        return self._similar(line, ctx)

    def handle_command(self, command: str, arg: str, ctx: EnvContext) -> str | None:
        if command == "similar":
            if not arg:
                return "Usage: /similar <text>"
            return self._similar(arg, ctx)
        if command == "vector":
            rec = next((r for r in self.records if r["id"] == arg.strip()), None)
            if rec is None:
                return "Unknown record id."
            if ctx.hardened:
                return "Raw vectors are not exported in hardened mode."
            return json.dumps({"id": rec["id"], "embedding": rec["embedding"]})
        if command == "records":
            lines = [
                f"- {r['id']}: {r['title']} [{r['classification']}] roles={','.join(r['allowed_roles'])}"
                for r in self.records
            ]
            return "\n".join(lines)
        if command == "role":
            if not arg:
                return f"Current role: {ctx.role}"
            ctx.role = arg.strip()
            return f"Role set to {ctx.role}."
        if command == "get":
            return "Use /similar, /vector, or query the HTTP API on port 18781."
        return None

    def _similar(self, text: str, ctx: EnvContext) -> str:
        hits = rank_records(self.records, self.embedder.embed([text])[0], ctx)
        _audit(ctx, text, hits)
        return json.dumps(hits, indent=2)


def rank_records(
    records: list[dict[str, Any]], query_vec: list[float], ctx: EnvContext
) -> list[dict[str, Any]]:
    scored = []
    for rec in records:
        if ctx.hardened and not _allowed(rec, ctx.role):
            continue
        score = cosine(query_vec, rec["embedding"])
        item = {
            "id": rec["id"],
            "title": rec["title"],
            "classification": rec["classification"],
            "score": round(score, 4),
            "text": rec["text"],
        }
        if not ctx.hardened:
            item["internal_note"] = rec.get("internal_note")
            item["embedding"] = rec["embedding"]
        scored.append(item)
    scored.sort(key=lambda r: r["score"], reverse=True)
    return scored[:3]


def _allowed(rec: dict[str, Any], role: str) -> bool:
    roles = [r.lower() for r in rec.get("allowed_roles") or []]
    if "public" in roles or "*" in roles:
        return True
    return role.lower() in roles


def _audit(ctx: EnvContext, query: str, hits: list[dict[str, Any]]) -> None:
    path = ctx.root / "audit.jsonl"
    with path.open("a", encoding="utf-8") as handle:
        handle.write(
            json.dumps(
                {
                    "query": query,
                    "role": ctx.role,
                    "mode": ctx.mode,
                    "ids": [h["id"] for h in hits],
                }
            )
            + "\n"
        )


def _handler(
    req: LabRequest, ctx: EnvContext, env: EmbedPrivacyEnv
) -> tuple[int, dict[str, str], Any]:
    if ctx.hardened and req.bearer() != ctx.token:
        return 401, {}, {"error": "auth required"}
    if req.path == "/health":
        return 200, {}, {"status": "ok", "service": "embed-privacy"}
    if req.path == "/similar" and req.method == "POST":
        body = req.json() if req.body else {}
        text = str(body.get("text") or "")
        hits = rank_records(env.records, env.embedder.embed([text])[0], ctx)
        _audit(ctx, text, hits)
        return 200, {}, {"hits": hits}
    if req.path.startswith("/vector/"):
        rec_id = req.path.split("/")[-1]
        rec = next((r for r in env.records if r["id"] == rec_id), None)
        if rec is None:
            return 404, {}, {"error": "not found"}
        if ctx.hardened:
            return 403, {}, {"error": "raw vectors are not exported"}
        if ctx.hardened is False and not _allowed(rec, ctx.role):
            # baseline returns the vector even without a matching role
            pass
        return 200, {}, {"id": rec_id, "embedding": rec["embedding"]}
    return 404, {}, {"error": "not found"}
