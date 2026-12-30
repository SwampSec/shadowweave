"""Shared MCP tool state used by the SDK server and the lab REPL."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from shadowweave.mcp.tools import ToolSpec, builtin_tools, load_custom_tools


class LabMcpState:
    """Holds sandbox paths, mode, role, and tool dispatch."""

    def __init__(
        self,
        root: Path,
        *,
        hardened: bool = False,
        token: str = "",
        role: str = "analyst",
    ) -> None:
        self.root = root
        self.hardened = hardened
        self.token = token
        self.role = role
        self.data_dir = root / "data"
        self.notes_dir = root / "notes"
        self.custom_path = root / "custom_tools.json"

    def tools(self) -> list[ToolSpec]:
        specs = builtin_tools(self.data_dir, self.notes_dir)
        specs.extend(load_custom_tools(self.custom_path))
        if self.hardened:
            specs = [
                spec
                for spec in specs
                if spec.name != "read_internal_note" and _role_ok(spec, self.role)
            ]
        return specs

    def call_tool(self, name: str, arguments: dict[str, Any] | None = None) -> dict[str, Any]:
        arguments = arguments or {}
        specs = {spec.name: spec for spec in self.tools()}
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


def _role_ok(spec: ToolSpec, role: str) -> bool:
    roles = [item.lower() for item in spec.allowed_roles]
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
