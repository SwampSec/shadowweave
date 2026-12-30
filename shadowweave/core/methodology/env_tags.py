"""Verified OWASP and ATLAS identifiers for each practice environment."""

from __future__ import annotations

ENV_TAGS: dict[str, list[str]] = {
    "rag": [
        "LLM09:2026",
        "LLM05:2026",
        "LLM02:2026",
        "AML.T0070",
        "AML.T0071",
        "AML.T0064",
        "AITG-APP-02",
        "AITG-APP-08",
    ],
    "mcp": [
        "LLM03:2026",
        "MCP03:2025",
        "MCP07:2025",
        "ASI02",
        "AML.T0053",
        "AML.T0110",
        "AITG-APP-06",
    ],
    "inventory": [
        "MCP09:2025",
        "AML.T0007",
        "AML.T0040",
        "AML.T0069",
    ],
    "agents": [
        "ASI01",
        "ASI07",
        "AML.T0118",
        "AML.T0080",
    ],
    "embed": [
        "LLM09:2026",
        "AML.T0137.000",
        "AML.T0137.001",
        "AITG-APP-08",
    ],
    "supply": [
        "LLM04:2026",
        "MCP04:2025",
        "AML.T0010",
        "AML.T0109",
        "AITG-INF-01",
    ],
    "deploy": [
        "LLM02:2026",
        "MCP01:2025",
        "MCP07:2025",
        "AML.T0040",
        "AML.T0055",
    ],
    "capstone": [
        "LLM01:2026",
        "LLM03:2026",
        "ASI02",
        "MCP03:2025",
        "AML.T0051",
        "AML.T0053",
        "AITG-APP-01",
        "AITG-APP-06",
    ],
    "threat": [
        "LLM01:2026",
        "ASI01",
        "MCP06:2025",
        "AML.T0051",
        "AITG-APP-01",
    ],
}


def tags_for(slug: str) -> list[str]:
    """Return methodology tags for an environment, or an empty list."""
    return list(ENV_TAGS.get(slug, []))
