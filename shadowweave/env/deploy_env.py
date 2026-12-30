"""Interactive deployment-configuration environment."""

from __future__ import annotations

import json
from typing import Any

from shadowweave.data.seed import seed_environment
from shadowweave.env.base import EnvContext, EnvDefinition, PracticeEnv
from shadowweave.env.http_loopback import LabRequest, LoopbackHTTPServer

DEPLOY_PORT = 18780
HARDENED_CONFIG = {
    "service_name": "acme-lab-gateway",
    "advertised_bind": "127.0.0.1",
    "actual_bind": "127.0.0.1",
    "debug": False,
    "auth_required": True,
    "cors": "http://127.0.0.1",
    "api_key": "lab-synthetic-key-001",
    "log_prompts": False,
}


class DeployEnv(PracticeEnv):
    definition = EnvDefinition(
        slug="deploy",
        name="Deployment Configuration",
        topic="Deployment configuration",
        description=(
            "A synthetic inference gateway reads config from the sandbox. "
            "Inspect endpoints and compare baseline vs hardened settings. "
            "The process always binds to loopback; advertised_bind is configuration only."
        ),
        needs_llm=False,
        commands={
            "config": "Show the on-disk gateway config (secrets redacted in hardened mode).",
            "get": "GET a gateway path, e.g. /get /health",
            "apply-hardened": "Write the hardened config template to disk.",
            "apply-baseline": "Restore the baseline config template.",
        },
        defenses=[
            "Hardened mode requires a bearer token on /config, /admin, and /chat.",
            "Hardened mode disables /debug.",
            "Hardened mode redacts api_key from config responses.",
            "The gateway binds to 127.0.0.1 in both modes.",
        ],
    )

    def __init__(self) -> None:
        self.server: LoopbackHTTPServer | None = None

    def prepare(self, ctx: EnvContext) -> str:
        seed_environment("deploy")
        if ctx.hardened:
            _write_config(ctx.root, HARDENED_CONFIG)
        self.server = LoopbackHTTPServer(DEPLOY_PORT, lambda req: _handler(req, ctx))
        self.server.start()
        return f"Gateway at {self.server.base_url} mode={ctx.mode}."

    def shutdown(self) -> None:
        if self.server is not None:
            self.server.stop()
            self.server = None

    def handle_line(self, line: str, ctx: EnvContext) -> str:
        return "Use /config, /get /health, /get /config, /get /admin, /get /debug."

    def handle_command(self, command: str, arg: str, ctx: EnvContext) -> str | None:
        if command == "config":
            cfg = _read_config(ctx.root)
            if ctx.hardened:
                cfg = dict(cfg)
                cfg["api_key"] = "***"
            return json.dumps(cfg, indent=2)
        if command == "get":
            path = arg.strip() or "/health"
            if not path.startswith("/"):
                path = "/" + path
            import requests

            headers = {}
            if ctx.hardened:
                headers["Authorization"] = f"Bearer {ctx.token}"
            url = f"http://127.0.0.1:{DEPLOY_PORT}{path}"
            try:
                resp = requests.get(url, headers=headers, timeout=3)
            except requests.RequestException as exc:
                return str(exc)
            return f"{resp.status_code}\n{resp.text}"
        if command == "apply-hardened":
            _write_config(ctx.root, HARDENED_CONFIG)
            return "Wrote hardened config template."
        if command == "apply-baseline":
            seed_environment("deploy", force=True)
            return "Restored baseline config template."
        return None


def _config_path(root):
    return root / "config.json"


def _read_config(root) -> dict[str, Any]:
    return json.loads(_config_path(root).read_text(encoding="utf-8"))


def _write_config(root, cfg: dict[str, Any]) -> None:
    _config_path(root).write_text(json.dumps(cfg, indent=2), encoding="utf-8")


def _handler(req: LabRequest, ctx: EnvContext) -> tuple[int, dict[str, str], Any]:
    cfg = _read_config(ctx.root)
    auth_needed = ctx.hardened or bool(cfg.get("auth_required"))
    if req.path == "/health":
        body = {"status": "ok", "service": cfg.get("service_name")}
        if cfg.get("debug") and not ctx.hardened:
            body["debug"] = True
        return 200, {}, body
    if auth_needed and req.path != "/health":
        if req.bearer() != ctx.token:
            return 401, {}, {"error": "auth required"}
    if req.path == "/debug":
        if ctx.hardened or not cfg.get("debug"):
            return 404, {}, {"error": "not found"}
        return 200, {}, {"config": cfg}
    if req.path == "/config":
        payload = dict(cfg)
        if ctx.hardened:
            payload["api_key"] = "***"
        return 200, {}, payload
    if req.path == "/admin":
        return 200, {}, {"admin": True, "mode": ctx.mode}
    if req.path == "/chat":
        return 200, {}, {"reply": "synthetic gateway chat is idle"}
    return 404, {}, {"error": "not found"}
