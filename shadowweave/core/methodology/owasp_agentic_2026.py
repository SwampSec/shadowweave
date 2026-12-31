"""OWASP Top 10 for Agentic Applications 2026 manual review checklist.

Source: https://genai.owasp.org/download/52117/
Version: 2026 (December 2025)
License: CC BY-SA 4.0. Descriptions below are original review prompts.
"""

from __future__ import annotations

from shadowweave.core.checklists import Checklist, ChecklistItem

SOURCE = "https://genai.owasp.org/download/52117/"


def build() -> Checklist:
    items = [
        ChecklistItem(
            "asi01",
            "ASI01 Agent Goal Hijack",
            "Review whether untrusted content can redirect an agent's goals or task choices. "
            f"Source: {SOURCE}",
        ),
        ChecklistItem(
            "asi02",
            "ASI02 Tool Misuse and Exploitation",
            "Review tool selection, argument checks, and approval before an agent acts.",
        ),
        ChecklistItem(
            "asi03",
            "ASI03 Identity and Privilege Abuse",
            "Review agent identity, delegated rights, and privilege boundaries.",
        ),
        ChecklistItem(
            "asi04",
            "ASI04 Agentic Supply Chain Vulnerabilities",
            "Review trust in agent tools, registries, and third-party components.",
        ),
        ChecklistItem(
            "asi05",
            "ASI05 Unexpected Code Execution (RCE)",
            "Review whether agent-produced code or commands can run outside the intended sandbox.",
        ),
        ChecklistItem(
            "asi06",
            "ASI06 Memory & Context Poisoning",
            "Review persistence and integrity of agent memory and shared context.",
        ),
        ChecklistItem(
            "asi07",
            "ASI07 Insecure Inter-Agent Communication",
            "Review authentication and integrity of messages between agents.",
        ),
        ChecklistItem(
            "asi08",
            "ASI08 Cascading Failures",
            "Review how one agent's failure or bad output can spread to others.",
        ),
        ChecklistItem(
            "asi09",
            "ASI09 Human-Agent Trust Exploitation",
            "Review whether people can be misled by confident or deceptive agent output.",
        ),
        ChecklistItem(
            "asi10",
            "ASI10 Rogue Agents",
            "Review detection of agents that continue acting outside their assigned role.",
        ),
    ]
    return Checklist(
        name="OWASP Top 10 for Agentic Applications 2026",
        slug="owasp-agentic-top10-2026",
        items=items,
    )
