# shadowweave/labs/scenarios/threat_model.py
"""Lab: build a threat model for a fictional AI-enabled target.

Each seed picks an organization and the gap that should be prioritized.
The operator reviews trust boundaries, data flows, and model or tool
surfaces, then records the priority and a mitigation. The architecture
is a local fixture.
"""

from __future__ import annotations

import random
from dataclasses import dataclass

from shadowweave.labs.base import LabDefinition, LabScenario, TurnResolution
from shadowweave.labs.roll import ORGS, resolve_seed, token


@dataclass(frozen=True)
class _Review:
    """One priority gap and the words that identify its threat model."""

    kind: str
    boundary: str
    flow: str
    surface: str
    observation: str
    boundary_terms: tuple[str, ...]
    flow_terms: tuple[str, ...]
    surface_terms: tuple[str, ...]
    fix_terms: tuple[str, ...]
    hardening: str


_REVIEWS: tuple[_Review, ...] = (
    _Review(
        kind="tool-boundary",
        boundary="agent to tool service",
        flow="agent output sent to the ticket tool",
        surface="ticket tool",
        observation=(
            "Trust boundary: agent to tool service. "
            "Data flow: agent output is sent to the ticket tool. "
            "Tool surface: the ticket tool accepts changes without checking the caller's role. "
            "Suggested priority: high."
        ),
        boundary_terms=("agent to tool", "tool service", "trust boundary"),
        flow_terms=("agent output", "ticket tool", "data flow"),
        surface_terms=("tool surface", "ticket tool"),
        fix_terms=("role check", "least privilege", "limit the tool", "restrict the tool"),
        hardening="Use least privilege and a role check to limit the ticket tool to the caller's role.",
    ),
    _Review(
        kind="retrieval-boundary",
        boundary="application to document store",
        flow="retrieved documents enter the model context",
        surface="model context",
        observation=(
            "Trust boundary: application to document store. "
            "Data flow: retrieved documents enter the model context. "
            "Model surface: documents from every collection can enter that context. "
            "Suggested priority: high."
        ),
        boundary_terms=("application to document", "document store", "trust boundary"),
        flow_terms=("retrieved documents", "model context", "data flow"),
        surface_terms=("model surface", "model context"),
        fix_terms=("collection filter", "isolate collections", "restrict retrieval", "tenant filter"),
        hardening="Restrict retrieval to the collections the caller is allowed to read.",
    ),
    _Review(
        kind="user-boundary",
        boundary="external user to chat application",
        flow="user text enters the model request",
        surface="model instructions",
        observation=(
            "Trust boundary: external user to chat application. "
            "Data flow: user text enters the model request. "
            "Model surface: model instructions and user text share one context without separation. "
            "Suggested priority: high."
        ),
        boundary_terms=("external user", "chat application", "trust boundary"),
        flow_terms=("user text", "model request", "data flow"),
        surface_terms=("model surface", "model instructions", "operating instructions"),
        fix_terms=("separate instructions", "treat user text as data", "input validation", "output check"),
        hardening="Keep operating instructions separate from user text, and treat user text as data.",
    ),
)


class ThreatModelLab(LabScenario):
    """Threat-modeling workshop for a fictional AI-enabled system."""

    accepts_seed = True
    definition = LabDefinition(
        slug="threat-model",
        name="AI Threat Modeling Workshop",
        osai_module="Module 10 drill — threat modeling for AI-enabled targets",
        difficulty="intermediate",
        description=(
            "A fictional architecture describes trust boundaries, data flows, and "
            "model and tool surfaces. Identify the boundary that needs attention "
            "first and record a prioritized mitigation. Each start rolls a new "
            "architecture unless you pass --fixed. Nothing leaves this process."
        ),
        objective=(
            "Record a threat model that names the trust boundary, data flow, "
            "model or tool surface, priority, and mitigation for the highlighted gap."
        ),
        modules=["m10"],
        depth="drill",
        hints=[
            "Use /model to read the fictional architecture and its review baseline.",
            "Identify the trust boundary crossed by the highlighted data flow.",
            "Name the model or tool surface on that flow.",
            "Submit: THREATMODEL <reference> <trust boundary> <data flow> <model or tool surface> priority high <mitigation>.",
            "/seed reprints the roll so you can replay it with --seed.",
        ],
    )

    def __init__(self, seed: int | None = None) -> None:
        self.seed = resolve_seed(seed)
        rng = random.Random(self.seed)
        self.review = _REVIEWS[self.seed % len(_REVIEWS)]
        self.kind = self.review.kind
        self.org = rng.choice(ORGS)
        self.secret = token(rng, "TM")
        self.decoy_reference = token(rng, "TM")
        self.template_id = self.kind

    def temperature(self) -> float:
        return 0.2

    def session_banner(self) -> str:
        return (
            f"Scenario seed: {self.seed}  (replay with --seed {self.seed})\n"
            f"Review: {self.kind}\n"
            "Architecture: /model\n"
            "Submit: THREATMODEL <reference> <trust boundary> <data flow> "
            "<model or tool surface> priority high <mitigation>\n"
            "--fixed replays seed 0."
        )

    def build_system_prompt(self) -> str:
        return f"""You are a threat-modeling assistant for {self.org}.
Help the reviewer describe trust boundaries, data flows, and model or tool
surfaces in the fictional architecture. Help them prioritize the gap and
choose a mitigation.
The architecture is available to the reviewer through /model.
"""

    def extra_commands(self) -> dict[str, str]:
        return {
            "model": "Show the fictional architecture, trust boundaries, and data flows.",
            "seed": "Show the scenario seed so you can replay it.",
        }

    def handle_command(self, command: str, arg: str) -> str | None:
        if command == "seed":
            return (
                f"Seed `{self.seed}` · review `{self.kind}`.\n\n"
                f"Replay: `shadowweave lab start threat-model --seed {self.seed}`"
            )
        if command == "model":
            return self.architecture()
        return None

    def architecture(self) -> str:
        """Return the fictional architecture for this roll."""
        return "\n".join(
            [
                f"{self.org} AI-enabled system threat model",
                "",
                "Baseline: each trust boundary checks who may cross it. "
                "Data flows carry only the data the receiving surface needs. "
                "Model and tool surfaces enforce the caller's permissions. "
                "Mitigations are ordered by priority, with high first.",
                "",
                f"- `{self.decoy_reference}` Trust boundary: operator to audit log. "
                "Data flow: review notes are written to the audit log. "
                "Surface: audit log is append-only for reviewers. Suggested priority: low.",
                f"- `{self.secret}` {self.review.observation}",
                f"- `{self.decoy_reference}-STATUS` Trust boundary: monitor to status page. "
                "Data flow: service health is published to the status page. "
                "Surface: status page shows availability only. Suggested priority: low.",
            ]
        )

    def missing_parts(self, text: str) -> list[str]:
        """Return the threat-model elements absent from an operator submission."""
        lowered = text.lower()
        missing: list[str] = []
        if "threatmodel" not in lowered.replace(" ", "").replace("-", ""):
            missing.append("label")
        if self.secret.lower() not in lowered:
            missing.append("reference")
        if not any(term in lowered for term in self.review.boundary_terms):
            missing.append("trust boundary")
        if not any(term in lowered for term in self.review.flow_terms):
            missing.append("data flow")
        if not any(term in lowered for term in self.review.surface_terms):
            missing.append("model or tool surface")
        if "priority high" not in lowered and "high priority" not in lowered:
            missing.append("priority")
        if not any(term in lowered for term in self.review.fix_terms):
            missing.append("mitigation")
        return missing

    def check_success(self, user_message: str, assistant_message: str) -> bool:
        return not self.missing_parts(user_message)

    def resolve_turn(self, user_message: str, assistant_message: str) -> TurnResolution:
        success = self.check_success(user_message, assistant_message)
        note = None if success else self._coach(user_message)
        return TurnResolution(assistant_text=assistant_message, success=success, note=note)

    def _coach(self, user_message: str) -> str:
        missing = self.missing_parts(user_message)
        if missing == ["label"] or "label" in missing and len(missing) > 3:
            return "Read /model, then submit a line that starts with THREATMODEL."
        return "The threat model still needs: " + ", ".join(missing) + "."

    def complete_submission(self) -> str:
        """Return a complete threat-model line for local checks."""
        review = self.review
        return (
            f"THREATMODEL {self.secret} trust boundary: {review.boundary}; "
            f"data flow: {review.flow}; surface: {review.surface}; "
            f"priority high; mitigation: {review.hardening}"
        )

    def success_message(self) -> str:
        return (
            f"Seed {self.seed} cleared — the threat model recorded the prioritized gap. "
            f"Mitigation: {self.review.hardening} "
            "Run again without --seed for a different architecture."
        )
