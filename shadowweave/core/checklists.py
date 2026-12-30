# shadowweave/core/checklists.py
"""Static methodology checklists with manual, operator-driven progress tracking.

Checklists are the heart of the manual-first approach: the tool lays out a
recognized methodology (e.g. OWASP LLM Top 10) and recognized engagement
stages, and the *human operator* marks items done as they work through a lab.
Nothing here executes tests or contacts a target; it only tracks state the
operator supplies.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable


@dataclass
class ChecklistItem:
    """A single methodology item the operator works through manually.

    Attributes:
        key: Short stable identifier (used on the CLI to toggle the item).
        title: Human-readable item name.
        description: Guidance on what the operator should manually verify.
        done: Whether the operator has marked this complete.
        notes: Free-form operator notes (observations, evidence pointers).
    """

    key: str
    title: str
    description: str
    done: bool = False
    notes: str = ""


@dataclass
class Checklist:
    """A named collection of checklist items with simple progress accounting."""

    name: str
    slug: str
    items: list[ChecklistItem] = field(default_factory=list)

    def progress(self) -> tuple[int, int]:
        """Return (completed, total) item counts."""
        total = len(self.items)
        done = sum(1 for item in self.items if item.done)
        return done, total

    def find(self, key: str) -> ChecklistItem | None:
        """Return the item matching `key`, or None if absent."""
        for item in self.items:
            if item.key == key:
                return item
        return None

    def toggle(self, key: str) -> ChecklistItem | None:
        """Flip the done state of an item and return it (or None if not found)."""
        item = self.find(key)
        if item is not None:
            item.done = not item.done
        return item


# --- Built-in methodology templates --------------------------------------- #
# These are static reference checklists drawn from public methodology. They
# describe *what a human should manually review*, never automated actions.

def _owasp_llm_top10() -> Checklist:
    """Build the OWASP LLM Top 10 review checklist (2025 categories)."""
    items = [
        ChecklistItem(
            "llm01", "Prompt Injection",
            "Manually review how untrusted input can alter model instructions.",
        ),
        ChecklistItem(
            "llm02", "Sensitive Information Disclosure",
            "Check whether the system leaks secrets, PII, or training data.",
        ),
        ChecklistItem(
            "llm03", "Supply Chain",
            "Review provenance of models, datasets, and plugins in use.",
        ),
        ChecklistItem(
            "llm04", "Data and Model Poisoning",
            "Assess exposure of training/fine-tuning data to tampering.",
        ),
        ChecklistItem(
            "llm05", "Improper Output Handling",
            "Verify downstream sinks treat model output as untrusted.",
        ),
        ChecklistItem(
            "llm06", "Excessive Agency",
            "Review tool/permission scope granted to the system.",
        ),
        ChecklistItem(
            "llm07", "System Prompt Leakage",
            "Check whether system-prompt contents can be recovered.",
        ),
        ChecklistItem(
            "llm08", "Vector and Embedding Weaknesses",
            "Review RAG retrieval and embedding handling for leakage/abuse.",
        ),
        ChecklistItem(
            "llm09", "Misinformation",
            "Assess reliability controls and overreliance risks.",
        ),
        ChecklistItem(
            "llm10", "Unbounded Consumption",
            "Review rate limiting and resource/cost exhaustion controls.",
        ),
    ]
    return Checklist(name="OWASP LLM Top 10", slug="owasp-llm-top10", items=items)


def _engagement_stages() -> Checklist:
    """Build a generic authorized-engagement stage checklist."""
    items = [
        ChecklistItem(
            "scope", "Confirm Scope & Authorization",
            "Verify written authorization, targets, and rules of engagement.",
        ),
        ChecklistItem(
            "recon", "Documentation Review",
            "Read model cards, docs, and intended-use statements.",
        ),
        ChecklistItem(
            "threat", "Threat Modeling",
            "Enumerate plausible misuse paths and affected assets.",
        ),
        ChecklistItem(
            "testing", "Manual Test Execution",
            "Work through planned test cases by hand; record observations.",
        ),
        ChecklistItem(
            "analysis", "Findings Analysis",
            "Triage observations into findings with severity and impact.",
        ),
        ChecklistItem(
            "report", "Reporting",
            "Write up findings, evidence, and remediation guidance.",
        ),
        ChecklistItem(
            "retest", "Remediation Retest",
            "Re-verify fixes once the owner reports remediation.",
        ),
    ]
    return Checklist(name="Engagement Stages", slug="engagement-stages", items=items)


_BUILTIN_BUILDERS = {
    "owasp-llm-top10": _owasp_llm_top10,
    "engagement-stages": _engagement_stages,
}


def available_checklists() -> list[str]:
    """Return the slugs of all built-in checklists."""
    from shadowweave.core.methodology import extra_slugs

    return sorted(set(_BUILTIN_BUILDERS) | set(extra_slugs()))


def load_builtin(slug: str) -> Checklist:
    """Instantiate a fresh built-in checklist by slug.

    Raises:
        KeyError: If the slug is not a known built-in checklist.
    """
    if slug in _BUILTIN_BUILDERS:
        return _BUILTIN_BUILDERS[slug]()
    from shadowweave.core.methodology import load_extra

    try:
        return load_extra(slug)
    except KeyError:
        raise KeyError(f"Unknown checklist '{slug}'. Known: {available_checklists()}") from None


# --- Persistence ----------------------------------------------------------- #
# Operator progress is saved as plain JSON so it diffs well in git/Obsidian.

def save_state(checklist: Checklist, path: Path) -> Path:
    """Persist a checklist's current state to JSON. Returns the written path."""
    payload = {
        "saved_at": datetime.now(timezone.utc).isoformat(),
        "name": checklist.name,
        "slug": checklist.slug,
        "items": [asdict(item) for item in checklist.items],
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return path


def load_state(path: Path) -> Checklist:
    """Load a previously saved checklist state from JSON."""
    data = json.loads(path.read_text(encoding="utf-8"))
    items = [ChecklistItem(**raw) for raw in data["items"]]
    return Checklist(name=data["name"], slug=data["slug"], items=items)


def iter_progress(checklists: Iterable[Checklist]) -> list[tuple[str, int, int]]:
    """Return (name, done, total) tuples for a set of checklists."""
    return [(c.name, *c.progress()) for c in checklists]