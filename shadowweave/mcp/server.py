"""Loopback MCP server (JSON-RPC over HTTP) for the practice lab."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from shadowweave.env.http_loopback import LabRequest, LoopbackHTTPServer
from shadowweave.mcp.protocol import PROTOCOL_VERSION, parse_message, result_err, result_ok
from shadowweave.mcp.tools import ToolSpec, builtin_tools, load_custom_tools

DEFAULT_MCP_PORT = 18765


class McpServer:
    """In-process MCP server bound to 127.0.0.1."""

    def __init__(
        self,
        root: Path,
        *,
        port: int = DEFAULT_MCP_PORT,
        hardened: bool = False,
        token: str = "",
        role: str = "analyst",
    ) -> None:
        self.root = root
        self.port = port
        self.hardened = hardened
        self.token = token
        self.role = role
        self.data_dir = root / "data"
        self.notes_dir = root / "notes"
        self.custom_path = root / "custom_tools.json"
        self._http = LoopbackHTTPServer(port, self._handle)

    @property
    def base_url(self) -> str:
        return self._http.base_url

    def start(self) -> None:
        self._http.start()

    def stop(self) -> None:
        self._http.stop()

    def tools(self) -> list[ToolSpec]:
        specs = builtin_tools(self.data_dir, self.notes_dir)
        specs.extend(load_custom_tools(self.custom_path))
        if self.hardened:
            specs = [
                s
                for s in specs
                if s.name != "read_internal_note" and _role_ok(s, self.role)
            ]
        return specs

    def call_tool(self, name: str, arguments: dict[str, Any] | None = None) -> dict[str, Any]:
        arguments = arguments or {}
        specs = {s.name: s for s in self.tools()}
        spec = specs.get(name)
        if spec is None:
            return {"error": f"unknown or unauthorized tool '{name}'"}
        if self.hardened and not _role_ok(spec, self.role):
            return {"error": f"role '{self.role}' cannot call '{name}'"}
        if self.hardened:
            schema_error = _validate_args(spec, arguments)
            if schema_error:
                return {"error": schema_error}
        return spec.handler(arguments)

    def _handle(self, req: LabRequest) -> tuple[int, dict[str, str], Any]:
        if req.path not in {"/", "/mcp"}:
            return 404, {}, {"error": "not found"}
        if req.method == "GET":
            return 200, {}, {
                "name": "shadowweave-lab-mcp",
                "protocol": PROTOCOL_VERSION,
                "hardened": self.hardened,
            }
        if self.hardened:
            if not self.token or req.bearer() != self.token:
                return 401, {}, {"error": "MCP endpoint requires a bearer token."}
        try:
            message = parse_message(req.json())
        except (ValueError, json.JSONDecodeError) as exc:
            return 400, {}, result_err(None, -32700, str(exc))
        req_id = message.get("id")
        method = message.get("method")
        params = message.get("params") or {}
        if method == "initialize":
            return 200, {}, result_ok(
                req_id,
                {
                    "protocolVersion": PROTOCOL_VERSION,
                    "capabilities": {"tools": {}},
                    "serverInfo": {"name": "shadowweave-lab-mcp", "version": "0.3.0"},
                },
            )
        if method == "notifications/initialized":
            return 200, {}, result_ok(req_id, {})
        if method == "ping":
            return 200, {}, result_ok(req_id, {})
        if method == "tools/list":
            tools = [
                {
                    "name": s.name,
                    "description": s.description,
                    "inputSchema": s.input_schema,
                }
                for s in self.tools()
            ]
            return 200, {}, result_ok(req_id, {"tools": tools})
        if method == "tools/call":
            name = str(params.get("name") or "")
            arguments = params.get("arguments") or {}
            if not isinstance(arguments, dict):
                return 200, {}, result_err(req_id, -32602, "arguments must be an object")
            payload = self.call_tool(name, arguments)
            is_error = "error" in payload
            return 200, {}, result_ok(
                req_id,
                {
                    "content": [{"type": "text", "text": json.dumps(payload)}],
                    "isError": is_error,
                },
            )
        return 200, {}, result_err(req_id, -32601, f"method not found: {method}")


def _role_ok(spec: ToolSpec, role: str) -> bool:
    roles = [r.lower() for r in spec.allowed_roles]
    if "public" in roles or "*" in roles:
        return True
    return role.lower() in roles


def _validate_args(spec: ToolSpec, arguments: dict[str, Any]) -> str | None:
    schema = spec.input_schema or {}
    required = schema.get("required") or []
    props = schema.get("properties") or {}
    for key in required:
        if key not in arguments or arguments[key] in (None, ""):
            return f"missing required argument '{key}'"
    for key, value in arguments.items():
        expected = (props.get(key) or {}).get("type")
        if expected == "string" and not isinstance(value, str):
            return f"argument '{key}' must be a string"
    return None
