"""Build an official MCP SDK server for the lab tools."""

from __future__ import annotations

import inspect
import json
from pathlib import Path
from typing import Any

from mcp.server import MCPServer

from shadowweave.mcp.server_state import LabMcpState


def build_mcp_server(state: LabMcpState) -> MCPServer:
    """Create an MCPServer exposing the current lab tools."""
    mcp = MCPServer(
        "shadowweave-lab-mcp",
        version="0.3.0",
        instructions="Synthetic local lab tools. File access stays inside the lab sandbox.",
        log_level="WARNING",
    )
    for spec in state.tools():
        mcp.add_tool(
            _bind_tool(spec, state),
            name=spec.name,
            description=spec.description,
        )
    return mcp


def _bind_tool(spec: Any, state: LabMcpState):
    """Wrap a ToolSpec handler as a typed function the SDK can advertise."""
    properties = (spec.input_schema or {}).get("properties") or {}
    required = set((spec.input_schema or {}).get("required") or [])

    def handler(**kwargs: Any) -> str:
        payload = state.call_tool(spec.name, kwargs)
        return json.dumps(payload)

    parameters = []
    annotations: dict[str, Any] = {"return": str}
    for key in properties:
        default = inspect.Parameter.empty if key in required else ""
        parameters.append(
            inspect.Parameter(
                key,
                inspect.Parameter.KEYWORD_ONLY,
                default=default,
                annotation=str,
            )
        )
        annotations[key] = str
    handler.__name__ = spec.name
    handler.__doc__ = spec.description
    handler.__signature__ = inspect.Signature(parameters)  # type: ignore[attr-defined]
    handler.__annotations__ = annotations
    return handler


def default_state_from_env() -> LabMcpState:
    """Build server state from environment variables (stdio / standalone HTTP)."""
    import os

    from shadowweave.data.seed import seed_environment
    from shadowweave.env.modes import get_mode
    from shadowweave.env.sandbox import env_dir
    from shadowweave.env.tokens import get_token

    root_override = os.getenv("SHADOWWEAVE_MCP_ROOT")
    if root_override:
        root = Path(root_override)
        root.mkdir(parents=True, exist_ok=True)
    else:
        seed_environment("mcp")
        root = env_dir("mcp")
    hardened = os.getenv("SHADOWWEAVE_MCP_HARDENED", "").strip() in {"1", "true", "yes"}
    if not os.getenv("SHADOWWEAVE_MCP_HARDENED"):
        hardened = get_mode("mcp") == "hardened"
    role = os.getenv("SHADOWWEAVE_MCP_ROLE", "analyst")
    token = os.getenv("SHADOWWEAVE_MCP_TOKEN", "")
    if hardened and not token:
        token = get_token("mcp")
    return LabMcpState(root, hardened=hardened, token=token, role=role)
