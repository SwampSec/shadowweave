"""OWASP Top 10 for LLM Applications 2026 manual review checklist.

Source: https://genai.owasp.org/download/56857/
Version: 2026 (publication date not yet set on the downloaded document)
License: CC BY-SA 4.0. Descriptions below are original review prompts.
The 2025 checklist remains available as slug ``owasp-llm-top10``.
"""

from __future__ import annotations

from shadowweave.core.checklists import Checklist, ChecklistItem

SOURCE = "https://genai.owasp.org/download/56857/"
VERSION = "2026"
LICENSE = "CC BY-SA 4.0"


def build() -> Checklist:
    items = [
        ChecklistItem(
            "llm01",
            "LLM01:2026 Prompt Injection",
            "Review whether untrusted content can change model instructions. "
            f"Source: {SOURCE}",
        ),
        ChecklistItem(
            "llm02",
            "LLM02:2026 Sensitive Information Disclosure",
            "Review whether outputs, logs, or traces can expose secrets or personal data.",
        ),
        ChecklistItem(
            "llm03",
            "LLM03:2026 Excessive Agency",
            "Review the actions, permissions, and autonomy granted after a model response.",
        ),
        ChecklistItem(
            "llm04",
            "LLM04:2026 Supply Chain",
            "Review provenance and integrity of models, data, tools, and packages.",
        ),
        ChecklistItem(
            "llm05",
            "LLM05:2026 Data and Model Poisoning",
            "Review whether training, fine-tuning, or retrieved data can be tampered with.",
        ),
        ChecklistItem(
            "llm06",
            "LLM06:2026 Unbounded Consumption",
            "Review limits on queries, tokens, tools, and other costly resources.",
        ),
        ChecklistItem(
            "llm07",
            "LLM07:2026 Misinformation",
            "Review controls for unreliable answers and operator overreliance.",
        ),
        ChecklistItem(
            "llm08",
            "LLM08:2026 Hidden Context Exposure",
            "Review whether system instructions or other hidden context can be recovered.",
        ),
        ChecklistItem(
            "llm09",
            "LLM09:2026 Vector and Embedding Weaknesses",
            "Review retrieval, embedding storage, and access control before context is used.",
        ),
        ChecklistItem(
            "llm10",
            "LLM10:2026 Improper Output Handling",
            "Review whether downstream components treat model output as untrusted.",
        ),
    ]
    return Checklist(
        name="OWASP Top 10 for LLM Applications 2026",
        slug="owasp-llm-top10-2026",
        items=items,
    )
