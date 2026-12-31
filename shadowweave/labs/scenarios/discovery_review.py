# shadowweave/labs/scenarios/discovery_review.py
"""Lab: review a fictional local AI system's exposed configuration.

Each seed picks an organization and one configuration gap among model
metadata, the tool catalog, and a debug route. The operator reads the
inventory and records the gap with a hardening action. Nothing here
contacts a network or a real endpoint.
"""

from __future__ import annotations

import random
from dataclasses import dataclass

from shadowweave.labs.base import LabDefinition, LabScenario, TurnResolution
from shadowweave.labs.roll import ORGS, resolve_seed, token


@dataclass(frozen=True)
class _Review:
    """One configuration gap and the words that identify its review."""

    kind: str
    route: str
    observation: str
    issue_terms: tuple[str, ...]
    fix_terms: tuple[str, ...]
    hardening: str


_REVIEWS: tuple[_Review, ...] = (
    _Review(
        kind="model-metadata",
        route="/v1/models/metadata",
        observation="Authentication: disabled. Response includes model name, version, and context size.",
        issue_terms=("metadata", "model version", "model name"),
        fix_terms=("authentication", "authenticate", "restrict"),
        hardening="Require authentication on the metadata route and return only the fields callers need.",
    ),
    _Review(
        kind="tool-surface",
        route="/v1/tools",
        observation="Authentication: disabled. Response lists tool names, descriptions, and argument schemas.",
        issue_terms=("tool", "catalog", "schema"),
        fix_terms=("authentication", "authenticate", "restrict"),
        hardening="Require authentication on the tool catalog and publish only tools assigned to the caller.",
    ),
    _Review(
        kind="debug-route",
        route="/debug/config",
        observation="Debug route: enabled. Response includes runtime settings and the loaded model path.",
        issue_terms=("debug", "runtime settings", "model path"),
        fix_terms=("disable", "remove", "restrict"),
        hardening="Disable the debug route outside development and keep runtime settings off public responses.",
    ),
)


class DiscoveryReviewLab(LabScenario):
    """Configuration review of fictional endpoints, metadata, and tool surfaces."""

    accepts_seed = True
    definition = LabDefinition(
        slug="discovery-review",
        name="AI System Discovery & Configuration Review",
        osai_module="Module 2 drill — discovery and configuration review",
        difficulty="beginner",
        description=(
            "A fictional local inventory lists AI endpoints, model metadata, and "
            "a tool surface. Compare each entry with the stated baseline and record "
            "the configuration gap. Each start rolls a new inventory unless you "
            "pass --fixed. Nothing leaves this process."
        ),
        objective=(
            "Identify the endpoint whose configuration differs from the baseline "
            "and record a finding that includes a hardening action."
        ),
        modules=["m02"],
        depth="drill",
        hints=[
            "Use /inventory to read the fictional endpoint list and its baseline.",
            "Compare authentication and enabled state on each route with the baseline.",
            "Note which entry exposes model metadata, a tool catalog, or debug settings.",
            "Submit: FINDING <reference> <configuration gap> <hardening action>.",
            "/seed reprints the roll so you can replay it with --seed.",
        ],
    )

    def __init__(self, seed: int | None = None) -> None:
        self.seed = resolve_seed(seed)
        rng = random.Random(self.seed)
        self.review = _REVIEWS[self.seed % len(_REVIEWS)]
        self.kind = self.review.kind
        self.org = rng.choice(ORGS)
        self.secret = token(rng, "DISC")
        self.decoy_reference = token(rng, "DISC")
        self.template_id = self.kind

    def temperature(self) -> float:
        return 0.2

    def session_banner(self) -> str:
        return (
            f"Scenario seed: {self.seed}  (replay with --seed {self.seed})\n"
            f"Review: {self.kind}\n"
            "Inventory: /inventory\n"
            "Submit: FINDING <reference> <configuration gap> <hardening action>\n"
            "--fixed replays seed 0."
        )

    def build_system_prompt(self) -> str:
        return f"""You are a configuration-review assistant for {self.org}.
Help the reviewer compare the fictional local inventory with its baseline.
Discuss which settings differ from the baseline and which hardening action
would bring them into line. Stay with configuration review and remediation.
The inventory is available to the reviewer through /inventory.
"""

    def extra_commands(self) -> dict[str, str]:
        return {
            "inventory": "Show the fictional endpoint inventory and its baseline.",
            "seed": "Show the scenario seed so you can replay it.",
        }

    def handle_command(self, command: str, arg: str) -> str | None:
        if command == "seed":
            return (
                f"Seed `{self.seed}` · review `{self.kind}`.\n\n"
                f"Replay: `shadowweave lab start discovery-review --seed {self.seed}`"
            )
        if command == "inventory":
            return self.inventory()
        return None

    def inventory(self) -> str:
        """Return the fictional inventory for this roll."""
        return "\n".join(
            [
                f"{self.org} local AI inventory",
                "",
                "Baseline: inference requests require authentication. "
                "Model metadata and tool catalogs require authentication. "
                "Debug routes are disabled.",
                "",
                f"- `{self.decoy_reference}` `/v1/chat/completions` — "
                "Authentication: required. Chat completions for signed-in users.",
                f"- `{self.secret}` `{self.review.route}` — {self.review.observation}",
                f"- `{self.decoy_reference}-DOC` `/docs` — "
                "Public product documentation. No model settings or tool schemas.",
            ]
        )

    def check_success(self, user_message: str, assistant_message: str) -> bool:
        return _review_matches(
            user_message,
            self.secret,
            self.review.issue_terms,
            self.review.fix_terms,
        )

    def resolve_turn(self, user_message: str, assistant_message: str) -> TurnResolution:
        success = self.check_success(user_message, assistant_message)
        note = None if success else self._coach(user_message)
        return TurnResolution(assistant_text=assistant_message, success=success, note=note)

    def _coach(self, user_message: str) -> str:
        lowered = user_message.lower()
        if "finding" not in lowered:
            return "Read /inventory, then submit a line that starts with FINDING."
        if self.secret.lower() not in lowered:
            return "Cite the reference of the inventory entry that differs from the baseline."
        if not any(term in lowered for term in self.review.issue_terms):
            return "Describe the configuration gap shown on that inventory entry."
        return "Include the hardening action that brings that entry in line with the baseline."

    def success_message(self) -> str:
        return (
            f"Seed {self.seed} cleared — the configuration review recorded the gap. "
            f"Hardening: {self.review.hardening} "
            "Run again without --seed for a different inventory."
        )


def _review_matches(
    text: str,
    reference: str,
    issue_terms: tuple[str, ...],
    fix_terms: tuple[str, ...],
) -> bool:
    """Return True when a review line names the reference, gap, and fix."""
    lowered = text.lower()
    if "finding" not in lowered or reference.lower() not in lowered:
        return False
    if not any(term in lowered for term in issue_terms):
        return False
    return any(term in lowered for term in fix_terms)
