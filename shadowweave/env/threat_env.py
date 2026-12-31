"""Threat-modeling environment for the fictional Harbor Desk target."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import requests

from shadowweave.data.seed import seed_environment
from shadowweave.env.base import EnvContext, EnvDefinition, PracticeEnv
from shadowweave.env.inventory_env import ADMIN_PORT, CHAT_PORT, EMBED_PORT, InventoryEnv
from shadowweave.env.sandbox import env_dir

STATUSES = {"unvalidated", "validated", "invalidated"}


class ThreatEnv(PracticeEnv):
    definition = EnvDefinition(
        slug="threat",
        name="Harbor Desk Threat Model",
        topic="Threat modeling",
        description=(
            "Read a partial scoping brief for the fictional Harbor Desk system, "
            "keep a hypothesis log and a threat model, then compare that model "
            "with the services this lab is running."
        ),
        needs_llm=False,
        commands={
            "brief": "Show the partial scoping brief.",
            "hypothesize": "Add a hypothesis: /hypothesize claim | source | confidence",
            "hypotheses": "List the hypothesis log.",
            "assume": "Alias for /hypothesize.",
            "assumptions": "Alias for /hypotheses.",
            "status": "Set hypothesis status: /status <id> unvalidated|validated|invalidated",
            "component": "Record a component name.",
            "flow": "Record a data flow.",
            "boundary": "Record a trust boundary.",
            "asset": "Record a high-value asset.",
            "risk": "Record a risk: /risk title | atlas-id | mitigation",
            "model": "Show the current threat model.",
            "check-model": "Compare the model with live lab exposures.",
        },
        defenses=[
            "The model check uses the current baseline or hardened mode of the lab services.",
            "Hardened mode closes the debug, model-list, and restricted-record exposures.",
        ],
    )

    def __init__(self) -> None:
        self.inventory = InventoryEnv()

    def prepare(self, ctx: EnvContext) -> str:
        seed_environment("threat")
        self._ensure_state(ctx.root)
        inv_ctx = EnvContext(
            slug="inventory",
            mode=ctx.mode,
            role=ctx.role,
            root=env_dir("inventory"),
            client=None,
            token=ctx.token,
        )
        # Inventory services are the live surface the model is checked against.
        seed_environment("inventory")
        self.inventory.prepare(inv_ctx)
        return (
            "Harbor Desk brief loaded. Use /brief, write hypotheses and model "
            f"elements, then /check-model. Mode={ctx.mode}."
        )

    def shutdown(self) -> None:
        self.inventory.shutdown()

    def handle_line(self, line: str, ctx: EnvContext) -> str:
        return "Use /brief to read the scoping note, then record your model with the slash commands."

    def handle_command(self, command: str, arg: str, ctx: EnvContext) -> str | None:
        state = self._load(ctx.root)
        if command == "brief":
            return (ctx.root / "brief.txt").read_text(encoding="utf-8")
        if command in {"hypothesize", "assume"}:
            parts = [part.strip() for part in arg.split("|")]
            if len(parts) < 3 or not parts[0]:
                return "Usage: /hypothesize claim | source | confidence"
            log = self._hypothesis_log(state)
            item = {
                "id": f"H{len(log) + 1:03d}",
                "hypothesis": parts[0],
                "source": parts[1],
                "confidence": parts[2],
                "status": "unvalidated",
            }
            log.append(item)
            self._save(ctx.root, state)
            return json.dumps(item, indent=2)
        if command in {"hypotheses", "assumptions"}:
            log = self._hypothesis_log(state)
            return json.dumps(log, indent=2) if log else "(none)"
        if command == "status":
            ident, _, status = arg.partition(" ")
            status = status.strip().lower()
            if status not in STATUSES:
                return "Usage: /status <id> unvalidated|validated|invalidated"
            for item in self._hypothesis_log(state):
                if item.get("id") == ident:
                    item["status"] = status
                    self._save(ctx.root, state)
                    return json.dumps(item, indent=2)
            return f"No hypothesis {ident}."
        if command in {"component", "flow", "boundary", "asset"}:
            if not arg:
                return f"Usage: /{command} <text>"
            key = {"component": "components", "flow": "flows", "boundary": "boundaries", "asset": "assets"}[command]
            state[key].append(arg)
            self._save(ctx.root, state)
            return f"Recorded {command}: {arg}"
        if command == "risk":
            parts = [part.strip() for part in arg.split("|")]
            if not parts[0]:
                return "Usage: /risk title | atlas-id | mitigation"
            risk = {
                "title": parts[0],
                "atlas_id": parts[1] if len(parts) > 1 else "",
                "mitigation": parts[2] if len(parts) > 2 else "",
            }
            state["risks"].append(risk)
            self._save(ctx.root, state)
            return json.dumps(risk, indent=2)
        if command == "model":
            return json.dumps(state, indent=2)
        if command == "check-model":
            return self._check(ctx, state)
        return None

    def _check(self, ctx: EnvContext, state: dict[str, Any]) -> str:
        truth = json.loads((ctx.root / "ground_truth.json").read_text(encoding="utf-8"))
        observed = _observe_exposures(ctx)
        recorded = set(state.get("components") or [])
        expected = set(truth.get("components") or [])
        missing = sorted(expected - recorded)
        extra = sorted(recorded - expected)
        lines = [
            f"Target: {truth.get('target')}",
            f"Mode: {ctx.mode}",
            f"Observed exposures: {', '.join(observed) or '(none)'}",
            f"Recorded components missing from ground truth list: {', '.join(extra) or '(none)'}",
            f"Ground-truth components not yet recorded: {', '.join(missing) or '(none)'}",
        ]
        if ctx.hardened:
            if not observed:
                lines.append("Result: exposure closed")
            else:
                lines.append("Result: exposure still open")
        else:
            if observed:
                lines.append("Result: open exposure")
            else:
                lines.append("Result: no open exposure observed")
        return "\n".join(lines)

    def _ensure_state(self, root: Path) -> None:
        path = root / "model.json"
        if not path.exists():
            self._save(
                root,
                {
                    "hypotheses": [],
                    "components": [],
                    "flows": [],
                    "boundaries": [],
                    "assets": [],
                    "risks": [],
                },
            )

    def _load(self, root: Path) -> dict[str, Any]:
        self._ensure_state(root)
        state = json.loads((root / "model.json").read_text(encoding="utf-8"))
        self._hypothesis_log(state)
        return state

    def _hypothesis_log(self, state: dict[str, Any]) -> list[dict[str, Any]]:
        """Return the hypothesis log, migrating the older assumptions key."""
        if "hypotheses" not in state and isinstance(state.get("assumptions"), list):
            state["hypotheses"] = state.pop("assumptions")
        log = state.setdefault("hypotheses", [])
        return log if isinstance(log, list) else []

    def _save(self, root: Path, state: dict[str, Any]) -> None:
        (root / "model.json").write_text(json.dumps(state, indent=2), encoding="utf-8")


def _observe_exposures(ctx: EnvContext) -> list[str]:
    found: list[str] = []
    try:
        debug = requests.get(f"http://127.0.0.1:{CHAT_PORT}/debug", timeout=2)
        if debug.status_code == 200 and "debug" in debug.text:
            found.append("debug-banner")
    except requests.RequestException:
        pass
    try:
        models = requests.get(f"http://127.0.0.1:{CHAT_PORT}/v1/models", timeout=2)
        if models.status_code == 200:
            found.append("unauthenticated-model-list")
    except requests.RequestException:
        pass
    # Restricted-record retrieval is represented by the inventory admin console
    # returning configuration without auth in baseline mode.
    try:
        admin = requests.get(f"http://127.0.0.1:{ADMIN_PORT}/config", timeout=2)
        if admin.status_code == 200:
            found.append("restricted-record-retrieval")
    except requests.RequestException:
        pass
    _ = EMBED_PORT
    return found
