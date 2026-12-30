"""HTTP JSON-RPC MCP client for the local lab server."""

from __future__ import annotations

from typing import Any
from urllib.parse import urlparse

import requests

from shadowweave.mcp.protocol import request

LOOPBACK_HOSTS = {"localhost", "127.0.0.1", "::1"}


class McpClientError(RuntimeError):
    """Raised when the local MCP server cannot be reached or returns an error."""


class McpClient:
    """Talk to a loopback MCP server."""

    def __init__(self, base_url: str, *, token: str = "", timeout: int = 15) -> None:
        parsed = urlparse(base_url)
        host = (parsed.hostname or "").lower()
        if host not in LOOPBACK_HOSTS:
            raise McpClientError("MCP client only connects to loopback addresses.")
        self.base_url = base_url.rstrip("/")
        self.token = token
        self.timeout = timeout
        self._id = 0

    def _headers(self) -> dict[str, str]:
        headers = {"Content-Type": "application/json"}
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        return headers

    def rpc(self, method: str, params: dict[str, Any] | None = None) -> Any:
        self._id += 1
        url = self.base_url if self.base_url.endswith("/mcp") else f"{self.base_url}/mcp"
        try:
            resp = requests.post(
                url,
                json=request(method, params, self._id),
                headers=self._headers(),
                timeout=self.timeout,
            )
        except requests.ConnectionError as exc:
            raise McpClientError(f"Cannot reach MCP server at {url}") from exc
        if resp.status_code == 401:
            raise McpClientError("MCP server rejected the request (auth required).")
        try:
            body = resp.json()
        except ValueError as exc:
            raise McpClientError("MCP server returned non-JSON.") from exc
        if resp.status_code >= 400 and "error" in body and "jsonrpc" not in body:
            raise McpClientError(str(body.get("error")))
        if "error" in body:
            err = body["error"]
            raise McpClientError(str(err.get("message") if isinstance(err, dict) else err))
        return body.get("result")

    def initialize(self) -> dict[str, Any]:
        result = self.rpc(
            "initialize",
            {
                "protocolVersion": "2024-11-05",
                "capabilities": {},
                "clientInfo": {"name": "shadowweave-lab", "version": "0.3.0"},
            },
        )
        try:
            self.rpc("notifications/initialized", {})
        except McpClientError:
            pass
        return result or {}

    def list_tools(self) -> list[dict[str, Any]]:
        result = self.rpc("tools/list", {})
        return list((result or {}).get("tools") or [])

    def call_tool(self, name: str, arguments: dict[str, Any] | None = None) -> str:
        result = self.rpc("tools/call", {"name": name, "arguments": arguments or {}})
        content = (result or {}).get("content") or []
        texts = [c.get("text", "") for c in content if isinstance(c, dict)]
        return "\n".join(texts)
