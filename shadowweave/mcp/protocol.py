"""Minimal JSON-RPC 2.0 helpers for the lab MCP transport."""

from __future__ import annotations

from typing import Any

PROTOCOL_VERSION = "2024-11-05"
JSONRPC = "2.0"


def request(method: str, params: dict[str, Any] | None = None, req_id: int | str = 1) -> dict[str, Any]:
    """Build a JSON-RPC request object."""
    payload: dict[str, Any] = {"jsonrpc": JSONRPC, "id": req_id, "method": method}
    if params is not None:
        payload["params"] = params
    return payload


def result_ok(req_id: Any, result: Any) -> dict[str, Any]:
    """Build a JSON-RPC success response."""
    return {"jsonrpc": JSONRPC, "id": req_id, "result": result}


def result_err(req_id: Any, code: int, message: str) -> dict[str, Any]:
    """Build a JSON-RPC error response."""
    return {"jsonrpc": JSONRPC, "id": req_id, "error": {"code": code, "message": message}}


def parse_message(data: Any) -> dict[str, Any]:
    """Validate a decoded JSON-RPC object."""
    if not isinstance(data, dict):
        raise ValueError("JSON-RPC message must be an object.")
    if data.get("jsonrpc") != JSONRPC:
        raise ValueError("Unsupported JSON-RPC version.")
    if "method" not in data and "result" not in data and "error" not in data:
        raise ValueError("JSON-RPC message missing method/result/error.")
    return data
