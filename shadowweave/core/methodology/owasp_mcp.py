"""OWASP MCP Top 10 manual review checklist.

Source: https://owasp.org/projects/mcp-top-10
Version: beta list labeled MCP01:2025 through MCP10:2025
License: CC BY-NC-SA 4.0. Descriptions below are original review prompts.
"""

from __future__ import annotations

from shadowweave.core.checklists import Checklist, ChecklistItem

SOURCE = "https://owasp.org/projects/mcp-top-10"


def build() -> Checklist:
    items = [
        ChecklistItem(
            "mcp01",
            "MCP01:2025 Token Mismanagement & Secret Exposure",
            "Review where MCP tokens and secrets are stored, logged, and rotated. "
            f"Source: {SOURCE}",
        ),
        ChecklistItem(
            "mcp02",
            "MCP02:2025 Privilege Escalation via Scope Creep",
            "Review whether MCP permissions stay limited to the approved scope.",
        ),
        ChecklistItem(
            "mcp03",
            "MCP03:2025 Tool Poisoning",
            "Review trust in tool descriptions and tool outputs before the model uses them.",
        ),
        ChecklistItem(
            "mcp04",
            "MCP04:2025 Software Supply Chain Attacks & Dependency Tampering",
            "Review provenance of MCP servers, packages, and tool dependencies.",
        ),
        ChecklistItem(
            "mcp05",
            "MCP05:2025 Command Injection & Execution",
            "Review whether untrusted input can influence commands or code the server runs.",
        ),
        ChecklistItem(
            "mcp06",
            "MCP06:2025 Prompt Injection via Contextual Payloads",
            "Review whether retrieved or tool-provided context can override instructions.",
        ),
        ChecklistItem(
            "mcp07",
            "MCP07:2025 Insufficient Authentication & Authorization",
            "Review identity checks and authorization on MCP servers, tools, and agents.",
        ),
        ChecklistItem(
            "mcp08",
            "MCP08:2025 Lack of Audit and Telemetry",
            "Review logging of tool calls, context changes, and user-agent actions.",
        ),
        ChecklistItem(
            "mcp09",
            "MCP09:2025 Shadow MCP Servers",
            "Review inventory and approval of MCP servers that are actually reachable.",
        ),
        ChecklistItem(
            "mcp10",
            "MCP10:2025 Context Injection & Over-Sharing",
            "Review whether context is scoped so one task or user cannot see another's data.",
        ),
    ]
    return Checklist(name="OWASP MCP Top 10", slug="owasp-mcp-top10", items=items)
