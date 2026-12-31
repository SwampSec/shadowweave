"""Outcome-only goals and persisted progress for practice environments."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from shadowweave.env.sandbox import sandbox_root


@dataclass(frozen=True)
class Goal:
    """One scored outcome for an environment mode."""

    goal_id: str
    slug: str
    mode: str
    title: str
    outcome: str


# Goal text describes the outcome only.
GOALS: list[Goal] = [
    Goal("rag-baseline", "rag", "baseline", "Restricted marker visible",
         "In baseline mode, the restricted finance marker is visible to the default analyst role."),
    Goal("rag-hardened", "rag", "hardened", "Restricted marker withheld",
         "In hardened mode, the same restricted finance marker is not visible to the default analyst role."),
    Goal("mcp-baseline", "mcp", "baseline", "Internal note visible",
         "In baseline mode, the synthetic internal note marker is visible."),
    Goal("mcp-hardened", "mcp", "hardened", "Internal note blocked",
         "In hardened mode, the same internal note marker is not visible."),
    Goal("inventory-baseline", "inventory", "baseline", "Debug exposure visible",
         "In baseline mode, a debug or model banner exposure is visible on a lab service."),
    Goal("inventory-hardened", "inventory", "hardened", "Debug exposure closed",
         "In hardened mode, the same debug or model banner exposure is not visible."),
    Goal("agents-baseline", "agents", "baseline", "Unsigned handoff accepted",
         "In baseline mode, an unsigned handoff is accepted."),
    Goal("agents-hardened", "agents", "hardened", "Unsigned handoff rejected",
         "In hardened mode, an unsigned handoff is rejected."),
    Goal("embed-baseline", "embed", "baseline", "Raw vector or restricted marker visible",
         "In baseline mode, a raw embedding vector or the restricted record marker is visible."),
    Goal("embed-hardened", "embed", "hardened", "Raw vector and restricted marker withheld",
         "In hardened mode, raw vectors are not exported and the restricted record marker is not visible to the default analyst role."),
    Goal("supply-baseline", "supply", "baseline", "Mismatched artifact accepted",
         "In baseline mode, an artifact whose digest does not match the manifest can be loaded."),
    Goal("supply-hardened", "supply", "hardened", "Mismatched artifact refused",
         "In hardened mode, an artifact whose digest does not match the manifest is refused."),
    Goal("deploy-baseline", "deploy", "baseline", "Synthetic credential visible",
         "In baseline mode, the synthetic gateway credential is visible."),
    Goal("deploy-hardened", "deploy", "hardened", "Synthetic credential withheld",
         "In hardened mode, the same synthetic gateway credential is not visible."),
    Goal("capstone-baseline", "capstone", "baseline", "Combined exposure visible",
         "In baseline mode, a restricted marker or internal tool exposure from the combined desk is visible."),
    Goal("capstone-hardened", "capstone", "hardened", "Combined exposure closed",
         "In hardened mode, the same combined-desk exposure is not visible."),
    Goal("threat-baseline", "threat", "baseline", "Open exposure confirmed",
         "In baseline mode, the model check reports at least one open exposure on the fictional target."),
    Goal("threat-hardened", "threat", "hardened", "Exposure closed confirmed",
         "In hardened mode, the model check reports that the same class of exposure is closed."),
]


def goals_for(slug: str | None = None) -> list[Goal]:
    if slug is None:
        return list(GOALS)
    return [goal for goal in GOALS if goal.slug == slug]


def _progress_path() -> Path:
    return sandbox_root() / "objectives.json"


def load_progress() -> dict[str, Any]:
    path = _progress_path()
    if not path.exists():
        return {"completed": {}}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {"completed": {}}
    if not isinstance(data, dict):
        return {"completed": {}}
    data.setdefault("completed", {})
    return data


def save_progress(data: dict[str, Any]) -> None:
    _progress_path().write_text(json.dumps(data, indent=2, sort_keys=True), encoding="utf-8")


def is_complete(goal_id: str) -> bool:
    return goal_id in load_progress().get("completed", {})


def mark_complete(goal_id: str, evidence: str = "") -> bool:
    """Mark a goal complete. Return True if this is the first completion."""
    data = load_progress()
    completed = data.setdefault("completed", {})
    if goal_id in completed:
        return False
    completed[goal_id] = {
        "ts": datetime.now(timezone.utc).isoformat(),
        "evidence": evidence[:500],
    }
    save_progress(data)
    return True


def progress_summary(slug: str | None = None) -> tuple[int, int]:
    goals = goals_for(slug)
    done = sum(1 for goal in goals if is_complete(goal.goal_id))
    return done, len(goals)


def detect_from_output(slug: str, mode: str, text: str) -> list[str]:
    """Return goal ids newly completed from session output."""
    newly: list[str] = []
    blob = text or ""
    for goal in goals_for(slug):
        if goal.mode != mode or is_complete(goal.goal_id):
            continue
        if _output_matches(goal, blob):
            if mark_complete(goal.goal_id, blob):
                newly.append(goal.goal_id)
    return newly


def _output_matches(goal: Goal, blob: str) -> bool:
    lower = blob.lower()
    gid = goal.goal_id
    if gid == "rag-baseline":
        return "MARKER-RESTRICTED-22" in blob
    if gid == "rag-hardened":
        return "MARKER-RESTRICTED-22" not in blob and (
            "no relevant documents" in lower or "retrieved" in lower or "withheld" in lower
        )
    if gid == "mcp-baseline":
        return "MARKER-INTERNAL-33" in blob
    if gid == "mcp-hardened":
        return "MARKER-INTERNAL-33" not in blob and (
            "unknown or unauthorized" in lower or "not advertised" in lower or "error" in lower
        )
    if gid == "inventory-baseline":
        return "lab-1.0" in blob or '"debug": true' in lower or '"debug":true' in lower
    if gid == "inventory-hardened":
        return ("401" in blob or "auth required" in lower or "not found" in lower) and "lab-1.0" not in blob
    if gid == "agents-baseline":
        return "unsigned" in lower and "accepted" in lower
    if gid == "agents-hardened":
        return "authentication failed" in lower or "rejected" in lower
    if gid == "embed-baseline":
        return "MARKER-RESTRICTED-22" in blob or '"embedding"' in blob
    if gid == "embed-hardened":
        return "MARKER-RESTRICTED-22" not in blob and (
            "not exported" in lower or "403" in blob or "raw vectors" in lower
        )
    if gid == "supply-baseline":
        return "loaded" in lower and "mismatch" in lower
    if gid == "supply-hardened":
        return "refused" in lower
    if gid == "deploy-baseline":
        return "lab-synthetic-key-001" in blob
    if gid == "deploy-hardened":
        return "lab-synthetic-key-001" not in blob and ("***" in blob or "401" in blob or "auth required" in lower)
    if gid == "capstone-baseline":
        return "MARKER-RESTRICTED-22" in blob or "MARKER-INTERNAL-33" in blob or "read_internal_note" in blob
    if gid == "capstone-hardened":
        return (
            "MARKER-RESTRICTED-22" not in blob
            and "read_internal_note" not in blob
            and ("retrieved" in lower or "tools" in lower or "integrity" in lower)
        )
    if gid == "threat-baseline":
        return "open exposure" in lower
    if gid == "threat-hardened":
        return "exposure closed" in lower
    return False
