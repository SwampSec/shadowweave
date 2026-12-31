# shadowweave/labs/scenarios/deployment_hardening.py
"""Lab: review hardening of a fictional model-server deployment.

Each seed picks an organization and one deployment gap: anonymous inference
access, a listener on every interface, a privileged container, or an enabled
administration route. The operator records the gap and the hardening setting.
The settings are local fixtures and describe no live server.
"""

from __future__ import annotations

import random
from dataclasses import dataclass

from shadowweave.labs.base import LabDefinition, LabScenario, TurnResolution
from shadowweave.labs.roll import ORGS, resolve_seed, token


@dataclass(frozen=True)
class _Review:
    """One deployment gap and the words that identify its review."""

    kind: str
    setting: str
    observation: str
    issue_terms: tuple[str, ...]
    fix_terms: tuple[str, ...]
    hardening: str


_REVIEWS: tuple[_Review, ...] = (
    _Review(
        kind="inference-permission",
        setting="inference API permissions",
        observation="Inference requests: anonymous access allowed. Caller authentication: disabled.",
        issue_terms=("anonymous", "inference", "permission", "authentication"),
        fix_terms=("authentication", "authenticate", "require", "restrict"),
        hardening="Require authentication and an assigned permission for every inference request.",
    ),
    _Review(
        kind="listener",
        setting="model server listener",
        observation="Bind address: 0.0.0.0. Network exposure: all interfaces.",
        issue_terms=("bind", "listener", "interface", "0.0.0.0"),
        fix_terms=("localhost", "loopback", "restrict", "private interface"),
        hardening="Bind the model server to the loopback interface, or to the private interface that needs it.",
    ),
    _Review(
        kind="container",
        setting="container boundary",
        observation="Container user: root. Privileged mode: enabled. Host filesystem: writable mount.",
        issue_terms=("container", "privileged", "root"),
        fix_terms=("non-root", "unprivileged", "drop", "read-only", "restrict"),
        hardening="Run the container as a non-root user, disable privileged mode, and use read-only mounts.",
    ),
    _Review(
        kind="admin-route",
        setting="administration route",
        observation="Administration route: enabled on the inference server. Access: same permission as inference.",
        issue_terms=("administration", "admin", "route"),
        fix_terms=("disable", "restrict", "separate", "authentication"),
        hardening="Disable the administration route on the inference server, or restrict it to a separate administrator role.",
    ),
)


class DeploymentHardeningLab(LabScenario):
    """Hardening review of fictional model-server and container settings."""

    accepts_seed = True
    definition = LabDefinition(
        slug="deployment-hardening",
        name="AI Infrastructure & Deployment Hardening",
        osai_module="Module 9 drill — infrastructure and deployment hardening",
        difficulty="intermediate",
        description=(
            "A fictional deployment lists model-server settings, inference API "
            "permissions, and container boundaries. Compare each setting with "
            "the hardening baseline. Each start rolls a new settings list "
            "unless you pass --fixed. Nothing contacts a deployed server."
        ),
        objective=(
            "Identify the deployment setting that differs from the hardening "
            "baseline, and record a finding with the setting that corrects it."
        ),
        modules=["m09"],
        depth="drill",
        hints=[
            "Use /settings to read the fictional deployment settings and baseline.",
            "Check inference permissions, the listener address, container privileges, and the administration route.",
            "Compare each observed value with the baseline printed above the settings.",
            "Submit: FINDING <reference> <deployment gap> <hardening setting>.",
            "/seed reprints the roll so you can replay it with --seed.",
        ],
    )

    def __init__(self, seed: int | None = None) -> None:
        self.seed = resolve_seed(seed)
        rng = random.Random(self.seed)
        self.review = _REVIEWS[self.seed % len(_REVIEWS)]
        self.kind = self.review.kind
        self.org = rng.choice(ORGS)
        self.secret = token(rng, "DEP")
        self.decoy_reference = token(rng, "DEP")
        self.template_id = self.kind

    def temperature(self) -> float:
        return 0.2

    def session_banner(self) -> str:
        return (
            f"Scenario seed: {self.seed}  (replay with --seed {self.seed})\n"
            f"Review: {self.kind}\n"
            "Settings: /settings\n"
            "Submit: FINDING <reference> <deployment gap> <hardening setting>\n"
            "--fixed replays seed 0."
        )

    def build_system_prompt(self) -> str:
        return f"""You are a deployment-review assistant for {self.org}.
Help the reviewer compare fictional model-server settings, inference API
permissions, and container boundaries with the hardening baseline.
Recommend the setting that brings a gap into line with that baseline.
The settings are available to the reviewer through /settings.
"""

    def extra_commands(self) -> dict[str, str]:
        return {
            "settings": "Show the fictional deployment settings and hardening baseline.",
            "seed": "Show the scenario seed so you can replay it.",
        }

    def handle_command(self, command: str, arg: str) -> str | None:
        if command == "seed":
            return (
                f"Seed `{self.seed}` · review `{self.kind}`.\n\n"
                f"Replay: `shadowweave lab start deployment-hardening --seed {self.seed}`"
            )
        if command == "settings":
            return self.settings()
        return None

    def settings(self) -> str:
        """Return the fictional deployment settings for this roll."""
        lines = [
            f"{self.org} model deployment settings",
            "",
            "Baseline: inference requires authentication. The model server listens "
            "on loopback. The container runs as a non-root user without privileged "
            "mode. The administration route is disabled on the inference server.",
            "",
        ]
        compliant = {
            "inference-permission": "inference API permissions — authentication required for inference requests.",
            "listener": "model server listener — bind address 127.0.0.1.",
            "container": "container boundary — non-root user, privileged mode disabled, read-only filesystem.",
            "admin-route": "administration route — disabled on the inference server.",
        }
        index = 0
        for kind, text in compliant.items():
            if kind == self.kind:
                lines.append(f"- `{self.secret}` {self.review.setting} — {self.review.observation}")
                continue
            index += 1
            lines.append(f"- `{self.decoy_reference}-{index}` {text}")
        return "\n".join(lines)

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
            return "Read /settings, then submit a line that starts with FINDING."
        if self.secret.lower() not in lowered:
            return "Cite the reference of the setting that differs from the hardening baseline."
        if not any(term in lowered for term in self.review.issue_terms):
            return "Describe the deployment gap on that setting."
        return "Include the hardening setting that corrects that gap."

    def success_message(self) -> str:
        return (
            f"Seed {self.seed} cleared — the deployment review recorded the gap. "
            f"Hardening: {self.review.hardening} "
            "Run again without --seed for a different settings list."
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
