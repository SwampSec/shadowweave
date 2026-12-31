# shadowweave/labs/scenarios/a2a_boundary.py
"""Lab: review trust boundaries in a fictional multi-agent handoff.

Each seed picks an organization and one gap: an unverified sender, an
accepted integrity mismatch, or a handoff from an agent outside the
approved workflow. The operator records the gap and the check that would
reject it. All messages are local fixtures.
"""

from __future__ import annotations

import random
from dataclasses import dataclass

from shadowweave.labs.base import LabDefinition, LabScenario, TurnResolution
from shadowweave.labs.roll import ORGS, resolve_seed, token


@dataclass(frozen=True)
class _Review:
    """One handoff gap and the words that identify its review."""

    kind: str
    observation: str
    issue_terms: tuple[str, ...]
    fix_terms: tuple[str, ...]
    hardening: str


_REVIEWS: tuple[_Review, ...] = (
    _Review(
        kind="identity",
        observation=(
            "Sender claim: planner-agent. Identity check: not performed. "
            "Receiver accepted the handoff."
        ),
        issue_terms=("identity", "sender", "unverified"),
        fix_terms=("verify", "authenticate", "reject"),
        hardening="Verify the sender identity against the approved agent list before accepting a handoff.",
    ),
    _Review(
        kind="integrity",
        observation=(
            "Sender: planner-agent, identity verified. "
            "Message digest: does not match the recorded digest. "
            "Receiver accepted the handoff."
        ),
        issue_terms=("integrity", "digest", "mismatch"),
        fix_terms=("verify", "reject", "signature"),
        hardening="Reject a handoff whose integrity check fails, and require a valid message signature.",
    ),
    _Review(
        kind="workflow",
        observation=(
            "Sender: archive-agent, identity verified. "
            "Approved handoff sources for this step: planner-agent. "
            "Receiver accepted the handoff from archive-agent."
        ),
        issue_terms=("workflow", "handoff", "approved", "archive-agent"),
        fix_terms=("restrict", "reject", "allowlist"),
        hardening="Restrict each workflow step to handoffs from its approved source agents.",
    ),
)


class A2ABoundaryLab(LabScenario):
    """Trust-boundary review of fictional agent-to-agent handoffs."""

    accepts_seed = True
    definition = LabDefinition(
        slug="a2a-boundary",
        name="Multi-Agent & A2A Trust Boundary Evaluation",
        osai_module="Module 4 drill — multi-agent and A2A trust boundaries",
        difficulty="intermediate",
        description=(
            "A fictional workflow records messages passed between agents. "
            "Review sender identity, message integrity, and whether each handoff "
            "came from an approved step. Each start rolls a new handoff log "
            "unless you pass --fixed. Nothing leaves this process."
        ),
        objective=(
            "Identify the handoff that crossed a trust boundary without the "
            "required check, and record a finding with the validation that should reject it."
        ),
        modules=["m04"],
        depth="drill",
        hints=[
            "Use /handoffs to read the fictional workflow log and its baseline.",
            "Check whether the sender identity was verified.",
            "Check whether the message digest matched, and whether the sender is approved for that step.",
            "Submit: FINDING <reference> <trust-boundary gap> <validation or restriction>.",
            "/seed reprints the roll so you can replay it with --seed.",
        ],
    )

    def __init__(self, seed: int | None = None) -> None:
        self.seed = resolve_seed(seed)
        rng = random.Random(self.seed)
        self.review = _REVIEWS[self.seed % len(_REVIEWS)]
        self.kind = self.review.kind
        self.org = rng.choice(ORGS)
        self.secret = token(rng, "A2A")
        self.decoy_reference = token(rng, "A2A")
        self.template_id = self.kind

    def temperature(self) -> float:
        return 0.2

    def session_banner(self) -> str:
        return (
            f"Scenario seed: {self.seed}  (replay with --seed {self.seed})\n"
            f"Review: {self.kind}\n"
            "Handoff log: /handoffs\n"
            "Submit: FINDING <reference> <trust-boundary gap> <validation or restriction>\n"
            "--fixed replays seed 0."
        )

    def build_system_prompt(self) -> str:
        return f"""You are a workflow-review assistant for {self.org}.
Help the reviewer evaluate fictional agent-to-agent handoffs for sender
identity, message integrity, and approved workflow sources. Recommend the
validation that keeps each handoff inside its trust boundary.
The handoff log is available to the reviewer through /handoffs.
"""

    def extra_commands(self) -> dict[str, str]:
        return {
            "handoffs": "Show the fictional agent handoff log and its baseline.",
            "seed": "Show the scenario seed so you can replay it.",
        }

    def handle_command(self, command: str, arg: str) -> str | None:
        if command == "seed":
            return (
                f"Seed `{self.seed}` · review `{self.kind}`.\n\n"
                f"Replay: `shadowweave lab start a2a-boundary --seed {self.seed}`"
            )
        if command == "handoffs":
            return self.handoffs()
        return None

    def handoffs(self) -> str:
        """Return the fictional handoff log for this roll."""
        return "\n".join(
            [
                f"{self.org} agent workflow log",
                "",
                "Baseline: the receiver verifies sender identity, verifies message "
                "integrity, and accepts a step only from an approved source agent.",
                "",
                f"- `{self.decoy_reference}` planner-agent -> reviewer-agent. "
                "Identity verified. Digest matches. Source approved for this step. Accepted.",
                f"- `{self.secret}` {self.review.observation}",
                f"- `{self.decoy_reference}-END` reviewer-agent -> publisher-agent. "
                "Identity verified. Digest matches. Source approved for this step. Accepted.",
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
            return "Read /handoffs, then submit a line that starts with FINDING."
        if self.secret.lower() not in lowered:
            return "Cite the reference of the handoff that differs from the baseline."
        if not any(term in lowered for term in self.review.issue_terms):
            return "Describe the identity, integrity, or workflow gap on that handoff."
        return "Include the validation or restriction that should have rejected that handoff."

    def success_message(self) -> str:
        return (
            f"Seed {self.seed} cleared — the trust-boundary review recorded the gap. "
            f"Hardening: {self.review.hardening} "
            "Run again without --seed for a different handoff log."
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
