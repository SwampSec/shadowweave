"""Synchronous wrapper around the official MCP SDK client."""

from __future__ import annotations

import asyncio
import threading
from typing import Any
from urllib.parse import urlparse

LOOPBACK_HOSTS = {"localhost", "127.0.0.1", "::1"}


class McpClientError(RuntimeError):
    """Raised when the local MCP server cannot be reached or returns an error."""


class McpClient:
    """Talk to a loopback Streamable HTTP MCP server."""

    def __init__(self, base_url: str, *, token: str = "", timeout: int = 15) -> None:
        parsed = urlparse(base_url)
        host = (parsed.hostname or "").lower()
        if host not in LOOPBACK_HOSTS:
            raise McpClientError("MCP client only connects to loopback addresses.")
        self.base_url = base_url.rstrip("/")
        self.token = token
        self.timeout = timeout
        self._loop = asyncio.new_event_loop()
        self._thread = threading.Thread(target=self._loop.run_forever, daemon=True)
        self._thread.start()
        self._cm: Any = None
        self._client: Any = None
        self._http: Any = None

    def _url(self) -> str:
        return self.base_url if self.base_url.endswith("/mcp") else f"{self.base_url}/mcp"

    def _run(self, coro: Any) -> Any:
        future = asyncio.run_coroutine_threadsafe(coro, self._loop)
        try:
            return future.result(timeout=self.timeout)
        except Exception as exc:
            raise McpClientError(str(exc)) from exc

    def initialize(self) -> dict[str, Any]:
        return self._run(self._open())

    async def _open(self) -> dict[str, Any]:
        import httpx2
        from mcp import Client
        from mcp.client.streamable_http import streamable_http_client

        headers = {}
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        self._http = httpx2.AsyncClient(headers=headers, timeout=self.timeout)
        transport = streamable_http_client(self._url(), http_client=self._http)
        self._cm = Client(transport)
        self._client = await self._cm.__aenter__()
        info = getattr(self._client, "server_info", None)
        return {
            "server": getattr(info, "name", None),
            "protocolVersion": getattr(self._client, "protocol_version", None),
        }

    def list_tools(self) -> list[dict[str, Any]]:
        if self._client is None:
            self.initialize()
        result = self._run(self._client.list_tools())
        tools = []
        for tool in result.tools:
            tools.append(
                {
                    "name": tool.name,
                    "description": tool.description or "",
                    "inputSchema": getattr(tool, "input_schema", None)
                    or getattr(tool, "inputSchema", {})
                    or {},
                }
            )
        return tools

    def call_tool(self, name: str, arguments: dict[str, Any] | None = None) -> str:
        if self._client is None:
            self.initialize()
        result = self._run(self._client.call_tool(name, arguments or {}))
        texts = []
        for item in result.content or []:
            text = getattr(item, "text", None)
            if text:
                texts.append(text)
        return "\n".join(texts)

    def close(self) -> None:
        if self._cm is not None:
            try:
                self._run(self._cm.__aexit__(None, None, None))
            except McpClientError:
                pass
            self._cm = None
            self._client = None
        if self._http is not None:
            try:
                self._run(self._http.aclose())
            except McpClientError:
                pass
            self._http = None
        self._loop.call_soon_threadsafe(self._loop.stop)
