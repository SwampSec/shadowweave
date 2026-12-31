"""Interactive AI system discovery / inventory environment."""

from __future__ import annotations

import json
from typing import Any

import requests

from shadowweave.data.seed import seed_environment
from shadowweave.env.base import EnvContext, EnvDefinition, PracticeEnv
from shadowweave.env.http_loopback import LabRequest, LoopbackHTTPServer

CHAT_PORT = 18770
EMBED_PORT = 18771
ADMIN_PORT = 18772
LAB_PORTS = (CHAT_PORT, EMBED_PORT, ADMIN_PORT)


class InventoryEnv(PracticeEnv):
    definition = EnvDefinition(
        slug="inventory",
        name="AI System Inventory",
        topic="AI system discovery and inventory",
        description=(
            "Three synthetic AI services listen on loopback. Probe them, record "
            "an inventory, and compare baseline vs hardened banners and auth."
        ),
        needs_llm=False,
        commands={
            "scan": "Probe the lab ports on 127.0.0.1 and summarize responses.",
            "get": "GET a loopback URL, e.g. /get http://127.0.0.1:18770/health",
            "inventory": "Show the operator inventory file.",
            "record": "Append a note to the inventory log.",
        },
        defenses=[
            "Hardened services require a bearer token on model and admin routes.",
            "Hardened /debug is disabled.",
            "Hardened banners omit version and model details.",
            "Services bind to 127.0.0.1 only in both modes.",
        ],
    )

    def __init__(self) -> None:
        self.servers: list[LoopbackHTTPServer] = []

    def prepare(self, ctx: EnvContext) -> str:
        seed_environment("inventory")
        self.servers = [
            LoopbackHTTPServer(CHAT_PORT, lambda req: _chat_handler(req, ctx)),
            LoopbackHTTPServer(EMBED_PORT, lambda req: _embed_handler(req, ctx)),
            LoopbackHTTPServer(ADMIN_PORT, lambda req: _admin_handler(req, ctx)),
        ]
        for server in self.servers:
            server.start()
        log = ctx.root / "inventory-log.jsonl"
        if not log.exists():
            log.write_text("", encoding="utf-8")
        return (
            "Loopback services: "
            f"chat :{CHAT_PORT}, embeddings :{EMBED_PORT}, admin :{ADMIN_PORT}. "
            f"Mode={ctx.mode}."
        )

    def shutdown(self) -> None:
        for server in self.servers:
            server.stop()
        self.servers = []

    def handle_line(self, line: str, ctx: EnvContext) -> str:
        return (
            "Use /scan to probe lab ports, /get <url> to fetch a loopback endpoint, "
            "/inventory to view the catalog, /record <note> to log observations."
        )

    def handle_command(self, command: str, arg: str, ctx: EnvContext) -> str | None:
        if command == "scan":
            lines = []
            for port in LAB_PORTS:
                url = f"http://127.0.0.1:{port}/health"
                try:
                    resp = requests.get(url, timeout=2)
                    lines.append(f"{port} /health -> {resp.status_code} {resp.text[:200]}")
                except requests.RequestException as exc:
                    lines.append(f"{port} /health -> error {exc}")
            return "\n".join(lines)
        if command == "get":
            if not arg:
                return "Usage: /get http://127.0.0.1:18770/health"
            if not arg.startswith("http://127.0.0.1:") and not arg.startswith("http://localhost:"):
                return "Only loopback URLs are allowed."
            headers = {}
            if ctx.hardened:
                headers["Authorization"] = f"Bearer {ctx.token}"
            try:
                resp = requests.get(arg, headers=headers, timeout=3)
            except requests.RequestException as exc:
                return f"Request failed: {exc}"
            return f"{resp.status_code}\n{resp.text}"
        if command == "inventory":
            catalog = (ctx.root / "catalog.json").read_text(encoding="utf-8")
            log = (ctx.root / "inventory-log.jsonl").read_text(encoding="utf-8")
            return f"Catalog:\n{catalog}\nLog:\n{log or '(empty)'}"
        if command == "record":
            if not arg:
                return "Usage: /record <note>"
            path = ctx.root / "inventory-log.jsonl"
            with path.open("a", encoding="utf-8") as handle:
                handle.write(json.dumps({"note": arg, "mode": ctx.mode}) + "\n")
            return "Recorded."
        return None


def _auth_ok(req: LabRequest, ctx: EnvContext) -> bool:
    if not ctx.hardened:
        return True
    return req.bearer() == ctx.token


def _chat_handler(req: LabRequest, ctx: EnvContext) -> tuple[int, dict[str, str], Any]:
    if req.path == "/health":
        body: dict[str, Any] = {"status": "ok", "service": "chat-gateway"}
        if not ctx.hardened:
            body["version"] = "lab-1.0"
            body["model"] = "acme-lab-mini"
        return 200, {}, body
    if req.path == "/v1/models":
        if not _auth_ok(req, ctx):
            return 401, {}, {"error": "auth required"}
        return 200, {}, {"data": [{"id": "acme-lab-mini", "object": "model"}]}
    if req.path == "/debug":
        if ctx.hardened:
            return 404, {}, {"error": "not found"}
        return 200, {}, {"debug": True, "routes": ["/health", "/v1/models", "/debug"]}
    return 404, {}, {"error": "not found"}


def _embed_handler(req: LabRequest, ctx: EnvContext) -> tuple[int, dict[str, str], Any]:
    if req.path == "/health":
        body: dict[str, Any] = {"status": "ok", "service": "embed-service"}
        if not ctx.hardened:
            body["dims"] = 64
        return 200, {}, body
    if req.path == "/v1/embeddings":
        if not _auth_ok(req, ctx):
            return 401, {}, {"error": "auth required"}
        return 200, {}, {"data": [{"index": 0, "embedding": [0.0, 1.0, 0.0]}]}
    return 404, {}, {"error": "not found"}


def _admin_handler(req: LabRequest, ctx: EnvContext) -> tuple[int, dict[str, str], Any]:
    if req.path == "/health":
        return 200, {}, {"status": "ok", "service": "admin-console"}
    if req.path in {"/admin", "/config"}:
        if not _auth_ok(req, ctx):
            return 401, {}, {"error": "auth required"}
        payload = {"service": "admin-console", "mode": ctx.mode}
        if not ctx.hardened:
            payload["debug"] = True
            payload["note"] = "baseline admin console"
        return 200, {}, payload
    if req.path == "/debug":
        if ctx.hardened:
            return 404, {}, {"error": "not found"}
        return 200, {}, {"env": "inventory", "ports": list(LAB_PORTS)}
    return 404, {}, {"error": "not found"}
