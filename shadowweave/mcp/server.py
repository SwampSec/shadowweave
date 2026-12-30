"""Loopback MCP server using the official SDK (Streamable HTTP)."""

from __future__ import annotations

import socket
import threading
import time
from pathlib import Path
from typing import Any

from shadowweave.mcp.sdk_app import build_mcp_server
from shadowweave.mcp.server_state import LabMcpState
from shadowweave.mcp.tools import ToolSpec

DEFAULT_MCP_PORT = 18765
LOOPBACK = "127.0.0.1"


class McpServer:
    """In-process Streamable HTTP MCP server bound to 127.0.0.1."""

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
        self.state = LabMcpState(root, hardened=hardened, token=token, role=role)
        self._uvicorn: Any = None
        self._thread: threading.Thread | None = None

    @property
    def base_url(self) -> str:
        return f"http://{LOOPBACK}:{self.port}"

    def tools(self) -> list[ToolSpec]:
        return self.state.tools()

    def call_tool(self, name: str, arguments: dict[str, Any] | None = None) -> dict[str, Any]:
        return self.state.call_tool(name, arguments)

    def start(self) -> None:
        if self._thread is not None:
            return
        import uvicorn

        mcp = build_mcp_server(self.state)
        app = mcp.streamable_http_app(host=LOOPBACK, stateless_http=True)
        if self.hardened:
            app = _BearerApp(app, self.token)
        config = uvicorn.Config(
            app,
            host=LOOPBACK,
            port=self.port,
            log_level="warning",
            access_log=False,
        )
        self._uvicorn = uvicorn.Server(config)
        self._thread = threading.Thread(target=self._uvicorn.run, daemon=True)
        self._thread.start()
        _wait_for_port(self.port)

    def stop(self) -> None:
        if self._uvicorn is not None:
            self._uvicorn.should_exit = True
        if self._thread is not None:
            self._thread.join(timeout=5)
        self._uvicorn = None
        self._thread = None


class _BearerApp:
    """Require a lab bearer token before the SDK app sees the request."""

    def __init__(self, app: Any, token: str) -> None:
        self.app = app
        self.token = token

    async def __call__(self, scope: dict[str, Any], receive: Any, send: Any) -> None:
        if scope.get("type") == "http":
            headers = {
                key.decode("latin1").lower(): value.decode("latin1")
                for key, value in scope.get("headers") or []
            }
            expected = f"Bearer {self.token}"
            if not self.token or headers.get("authorization") != expected:
                body = b'{"error":"MCP endpoint requires a bearer token."}'
                await send(
                    {
                        "type": "http.response.start",
                        "status": 401,
                        "headers": [
                            (b"content-type", b"application/json"),
                            (b"content-length", str(len(body)).encode("ascii")),
                        ],
                    }
                )
                await send({"type": "http.response.body", "body": body})
                return
        await self.app(scope, receive, send)


def _wait_for_port(port: int, timeout: float = 5.0) -> None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.settimeout(0.2)
            if sock.connect_ex((LOOPBACK, port)) == 0:
                return
        time.sleep(0.05)
    raise RuntimeError(f"MCP server did not bind to {LOOPBACK}:{port}")
