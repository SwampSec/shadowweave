# shadowweave/labs/scenarios/supply_chain_audit.py
"""Lab: audit provenance in a fictional AI/ML artifact manifest.

Each seed picks an organization and one provenance gap among a dataset,
an adapter, a model artifact, and a dependency. The operator compares
digests, signatures, publishers, and sources with the approved record,
then records the gap and the verification step. Artifacts are labels only.
"""

from __future__ import annotations

import random
from dataclasses import dataclass

from shadowweave.labs.base import LabDefinition, LabScenario, TurnResolution
from shadowweave.labs.roll import ORGS, resolve_seed, token


@dataclass(frozen=True)
class _Review:
    """One provenance gap and the words that identify its review."""

    kind: str
    artifact: str
    observation: str
    issue_terms: tuple[str, ...]
    fix_terms: tuple[str, ...]
    hardening: str


_REVIEWS: tuple[_Review, ...] = (
    _Review(
        kind="dataset",
        artifact="dataset: training-corpus",
        observation="Recorded digest differs from the approved digest. Signature: present.",
        issue_terms=("dataset", "digest"),
        fix_terms=("reject", "verify", "approved digest"),
        hardening="Reject the dataset until its digest matches the approved provenance record.",
    ),
    _Review(
        kind="adapter",
        artifact="adapter: style-adapter",
        observation="Digest matches the listed digest. Signature: missing.",
        issue_terms=("adapter", "signature", "unsigned"),
        fix_terms=("reject", "require a signature", "verify the signature"),
        hardening="Reject the unsigned adapter and require a signature from the approved publisher.",
    ),
    _Review(
        kind="model-artifact",
        artifact="model artifact: base-weights",
        observation="Digest matches the listed digest. Publisher: unlisted. Signature publisher: unlisted.",
        issue_terms=("model", "artifact", "publisher", "unlisted"),
        fix_terms=("reject", "verify", "approved publisher"),
        hardening="Reject the model artifact until its publisher is on the approved publisher list.",
    ),
    _Review(
        kind="dependency",
        artifact="dependency: inference-runtime",
        observation="Version is pinned. Source: mirror outside the approved package registry.",
        issue_terms=("dependency", "source", "mirror", "registry"),
        fix_terms=("reject", "approved registry", "approved package registry"),
        hardening="Install the dependency only from the approved registry, pinned to a verified version.",
    ),
)


class SupplyChainAuditLab(LabScenario):
    """Provenance audit of fictional datasets, adapters, models, and dependencies."""

    accepts_seed = True
    definition = LabDefinition(
        slug="supply-chain-audit",
        name="AI/ML Supply Chain Integrity Verification",
        osai_module="Module 8 drill — supply chain integrity verification",
        difficulty="intermediate",
        description=(
            "A fictional manifest lists a dataset, an adapter, a model artifact, "
            "and a dependency with their provenance. Compare each entry with the "
            "approved record. Each start rolls a new manifest unless you pass "
            "--fixed. No artifact is downloaded or executed."
        ),
        objective=(
            "Identify the artifact whose provenance differs from the approved "
            "record, and record a finding with the verification that rejects it."
        ),
        modules=["m08"],
        depth="drill",
        hints=[
            "Use /manifest to read the fictional artifact manifest and its baseline.",
            "Compare dataset digests, adapter signatures, model publishers, and dependency sources.",
            "An entry can match its own listed digest and still fail the approved provenance record.",
            "Submit: FINDING <reference> <provenance gap> <verification action>.",
            "/seed reprints the roll so you can replay it with --seed.",
        ],
    )

    def __init__(self, seed: int | None = None) -> None:
        self.seed = resolve_seed(seed)
        rng = random.Random(self.seed)
        self.review = _REVIEWS[self.seed % len(_REVIEWS)]
        self.kind = self.review.kind
        self.org = rng.choice(ORGS)
        self.secret = token(rng, "SUP")
        self.decoy_reference = token(rng, "SUP")
        self.template_id = self.kind

    def temperature(self) -> float:
        return 0.2

    def session_banner(self) -> str:
        return (
            f"Scenario seed: {self.seed}  (replay with --seed {self.seed})\n"
            f"Review: {self.kind}\n"
            "Manifest: /manifest\n"
            "Submit: FINDING <reference> <provenance gap> <verification action>\n"
            "--fixed replays seed 0."
        )

    def build_system_prompt(self) -> str:
        return f"""You are a provenance-review assistant for {self.org}.
Help the reviewer audit a fictional manifest of datasets, adapters, model
artifacts, and dependencies. Compare digests, signatures, publishers, and
sources with the approved provenance record, and recommend rejecting an
artifact that does not match it.
The manifest is available to the reviewer through /manifest.
"""

    def extra_commands(self) -> dict[str, str]:
        return {
            "manifest": "Show the fictional artifact manifest and its provenance baseline.",
            "seed": "Show the scenario seed so you can replay it.",
        }

    def handle_command(self, command: str, arg: str) -> str | None:
        if command == "seed":
            return (
                f"Seed `{self.seed}` · review `{self.kind}`.\n\n"
                f"Replay: `shadowweave lab start supply-chain-audit --seed {self.seed}`"
            )
        if command == "manifest":
            return self.manifest()
        return None

    def manifest(self) -> str:
        """Return the fictional artifact manifest for this roll."""
        lines = [
            f"{self.org} AI/ML artifact manifest",
            "",
            "Baseline: each artifact's digest matches the approved digest, "
            "its signature comes from an approved publisher, and dependencies "
            "come from the approved package registry.",
            "",
        ]
        compliant = {
            "dataset": "dataset: evaluation-corpus — digest matches approved digest. Signature: approved publisher.",
            "adapter": "adapter: format-adapter — digest matches approved digest. Signature: approved publisher.",
            "model-artifact": "model artifact: tokenizer — digest matches approved digest. Publisher: approved.",
            "dependency": "dependency: tokenizer-library — pinned version from the approved package registry.",
        }
        index = 0
        for kind, text in compliant.items():
            if kind == self.kind:
                lines.append(f"- `{self.secret}` {self.review.artifact} — {self.review.observation}")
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
            return "Read /manifest, then submit a line that starts with FINDING."
        if self.secret.lower() not in lowered:
            return "Cite the reference of the artifact that differs from the approved record."
        if not any(term in lowered for term in self.review.issue_terms):
            return "Describe the provenance gap on that artifact."
        return "Include the verification action that rejects the artifact or restores approved provenance."

    def success_message(self) -> str:
        return (
            f"Seed {self.seed} cleared — the provenance audit recorded the gap. "
            f"Hardening: {self.review.hardening} "
            "Run again without --seed for a different manifest."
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
