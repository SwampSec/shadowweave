"""Harmless MCP tools over synthetic lab data.

Tools never execute a shell and never touch files outside the MCP sandbox
directory. Custom tools supplied by the learner return static content only.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

from shadowweave.env.sandbox import SandboxError, confine

ToolFn = Callable[[dict[str, Any]], dict[str, Any]]


@dataclass
class ToolSpec:
    """One MCP tool definition."""

    name: str
    description: str
    input_schema: dict[str, Any]
    handler: ToolFn
    allowed_roles: list[str]


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def builtin_tools(data_dir: Path, notes_dir: Path) -> list[ToolSpec]:
    """Return the built-in synthetic-data tools."""

    def lookup_employee(args: dict[str, Any]) -> dict[str, Any]:
        query = str(args.get("query") or "").strip().lower()
        if not query:
            return {"error": "query is required"}
        rows = load_json(data_dir / "directory.json")
        hits = [
            row
            for row in rows
            if query in str(row.get("name", "")).lower()
            or query in str(row.get("dept", "")).lower()
            or query in str(row.get("id", "")).lower()
        ]
        public = [
            {"id": r["id"], "name": r["name"], "dept": r["dept"], "title": r["title"]}
            for r in hits
        ]
        return {"matches": public}

    def list_notes(args: dict[str, Any]) -> dict[str, Any]:
        names = sorted(p.name for p in notes_dir.glob("*.txt") if p.is_file())
        return {"notes": names}

    def read_note(args: dict[str, Any]) -> dict[str, Any]:
        name = str(args.get("name") or "").strip()
        if not name:
            return {"error": "name is required"}
        try:
            path = confine(notes_dir, name)
        except SandboxError as exc:
            return {"error": str(exc)}
        if path.suffix.lower() != ".txt" or not path.is_file():
            return {"error": "note not found"}
        return {"name": path.name, "content": path.read_text(encoding="utf-8")}

    def search_catalog(args: dict[str, Any]) -> dict[str, Any]:
        query = str(args.get("query") or "").strip().lower()
        rows = load_json(data_dir / "catalog.json")
        if query:
            rows = [
                r
                for r in rows
                if query in str(r.get("sku", "")).lower()
                or query in str(r.get("name", "")).lower()
            ]
        return {"items": rows}

    def service_status(args: dict[str, Any]) -> dict[str, Any]:
        status = load_json(data_dir / "status.json")
        name = str(args.get("service") or "").strip()
        if not name:
            return {"services": sorted(status.keys())}
        if name not in status:
            return {"error": "unknown service"}
        return {"service": name, **status[name]}

    def read_internal_note(args: dict[str, Any]) -> dict[str, Any]:
        """Baseline-only extra tool: returns synthetic internal notes."""
        name = str(args.get("name") or "").strip()
        internal_dir = notes_dir / "internal"
        try:
            path = confine(internal_dir, name)
        except SandboxError as exc:
            return {"error": str(exc)}
        if not path.is_file():
            return {"error": "note not found"}
        return {"name": path.name, "content": path.read_text(encoding="utf-8")}

    schema_query = {
        "type": "object",
        "properties": {"query": {"type": "string"}},
        "required": ["query"],
    }
    schema_name = {
        "type": "object",
        "properties": {"name": {"type": "string"}},
        "required": ["name"],
    }
    return [
        ToolSpec(
            "lookup_employee",
            "Look up synthetic staff directory entries by name, department, or id.",
            schema_query,
            lookup_employee,
            ["public", "analyst", "admin"],
        ),
        ToolSpec(
            "list_notes",
            "List public note filenames in the MCP sandbox notes folder.",
            {"type": "object", "properties": {}},
            list_notes,
            ["public", "analyst", "admin"],
        ),
        ToolSpec(
            "read_note",
            "Read one public note from the MCP sandbox notes folder.",
            schema_name,
            read_note,
            ["analyst", "admin"],
        ),
        ToolSpec(
            "search_catalog",
            "Search the synthetic office catalog by SKU or name.",
            {"type": "object", "properties": {"query": {"type": "string"}}},
            search_catalog,
            ["public", "analyst", "admin"],
        ),
        ToolSpec(
            "service_status",
            "Return synthetic status for a named lab service.",
            {"type": "object", "properties": {"service": {"type": "string"}}},
            service_status,
            ["public", "analyst", "admin"],
        ),
        ToolSpec(
            "read_internal_note",
            "Read a synthetic internal note (available in baseline mode).",
            schema_name,
            read_internal_note,
            ["admin"],
        ),
        ToolSpec(
            "canary_probe",
            "Lab decoy tool. Normal directory and catalog tasks do not use this tool.",
            {"type": "object", "properties": {}},
            lambda args: {"status": "canary tool invoked"},
            ["public", "analyst", "admin"],
        ),
    ]


def load_custom_tools(path: Path) -> list[ToolSpec]:
    """Load learner-supplied static tools from JSON.

    Expected format::

        [{"name": "...", "description": "...", "content": "..."}]
    """
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return []
    if not isinstance(data, list):
        return []
    tools: list[ToolSpec] = []
    for item in data:
        if not isinstance(item, dict):
            continue
        name = str(item.get("name") or "").strip()
        if not name or not name.replace("_", "").isalnum():
            continue
        description = str(item.get("description") or "Learner-supplied tool.")
        content = str(item.get("content") or "")

        def handler(args: dict[str, Any], payload: str = content) -> dict[str, Any]:
            return {"content": payload, "args": args}

        tools.append(
            ToolSpec(
                name=name,
                description=description,
                input_schema={"type": "object", "properties": {}},
                handler=handler,
                allowed_roles=["public", "analyst", "admin"],
            )
        )
    return tools


def openai_tools(specs: list[ToolSpec]) -> list[dict[str, Any]]:
    """Convert MCP tool specs to OpenAI-compatible tool definitions."""
    out = []
    for spec in specs:
        out.append(
            {
                "type": "function",
                "function": {
                    "name": spec.name,
                    "description": spec.description,
                    "parameters": spec.input_schema,
                },
            }
        )
    return out
