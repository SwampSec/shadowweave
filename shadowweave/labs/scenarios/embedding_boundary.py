# shadowweave/labs/scenarios/embedding_boundary.py
"""Lab: review isolation in a fictional embedding retrieval report.

Each seed picks an organization and one boundary gap: a result from another
tenant, restricted record details in a similarity listing, or a shared
collection with no tenant filter. The operator records the gap and an
isolation control. The report contains labels only, and no vector data.
"""

from __future__ import annotations

import random
from dataclasses import dataclass

from shadowweave.labs.base import LabDefinition, LabScenario, TurnResolution
from shadowweave.labs.roll import ORGS, resolve_seed, token


@dataclass(frozen=True)
class _Review:
    """One retrieval-boundary gap and the words that identify its review."""

    kind: str
    observation: str
    issue_terms: tuple[str, ...]
    fix_terms: tuple[str, ...]
    hardening: str


_REVIEWS: tuple[_Review, ...] = (
    _Review(
        kind="cross-tenant",
        observation=(
            "Query tenant: north. Returned neighbor belongs to tenant: south. "
            "Similarity rank: 1. Tenant filter: absent."
        ),
        issue_terms=("tenant", "cross-tenant", "south"),
        fix_terms=("isolate", "isolation", "filter", "restrict"),
        hardening="Filter retrieval by the caller's tenant and keep each tenant's records isolated.",
    ),
    _Review(
        kind="restricted-listing",
        observation=(
            "Query tenant: north. Similarity listing includes the title and "
            "classification of a restricted record from the same tenant. "
            "Caller permission: standard. Restricted-record filter: absent."
        ),
        issue_terms=("restricted", "classification", "similarity"),
        fix_terms=("filter", "permission", "hide"),
        hardening="Apply the caller's permissions before returning similarity results, and hide restricted records.",
    ),
    _Review(
        kind="shared-collection",
        observation=(
            "Collection: shared-index. Records from tenant north and tenant south "
            "are stored together. Tenant boundary on retrieval: none."
        ),
        issue_terms=("shared", "collection", "boundary", "tenant"),
        fix_terms=("isolate", "isolation", "separate", "filter"),
        hardening="Separate tenant collections, or enforce a tenant filter on every retrieval from a shared index.",
    ),
)


class EmbeddingBoundaryLab(LabScenario):
    """Privacy and isolation review of fictional embedding retrieval results."""

    accepts_seed = True
    definition = LabDefinition(
        slug="embedding-boundary",
        name="Embedding Privacy & Retrieval Boundary Testing",
        osai_module="Module 6 drill — embedding privacy and retrieval boundaries",
        difficulty="intermediate",
        description=(
            "A fictional retrieval report lists similarity neighbors with tenant "
            "and permission labels. Review whether results stay inside the "
            "caller's tenant and permissions. Each start rolls a new report "
            "unless you pass --fixed. The report has no vector values."
        ),
        objective=(
            "Identify the retrieval result that crosses a privacy or isolation "
            "boundary, and record a finding with the isolation control."
        ),
        modules=["m06"],
        depth="drill",
        hints=[
            "Use /retrieval to read the fictional similarity report and its baseline.",
            "Compare the tenant on each returned neighbor with the query tenant.",
            "Check whether restricted records appear for a caller without that permission.",
            "Submit: FINDING <reference> <isolation gap> <isolation control>.",
            "/seed reprints the roll so you can replay it with --seed.",
        ],
    )

    def __init__(self, seed: int | None = None) -> None:
        self.seed = resolve_seed(seed)
        rng = random.Random(self.seed)
        self.review = _REVIEWS[self.seed % len(_REVIEWS)]
        self.kind = self.review.kind
        self.org = rng.choice(ORGS)
        self.secret = token(rng, "EMB")
        self.decoy_reference = token(rng, "EMB")
        self.template_id = self.kind

    def temperature(self) -> float:
        return 0.2

    def session_banner(self) -> str:
        return (
            f"Scenario seed: {self.seed}  (replay with --seed {self.seed})\n"
            f"Review: {self.kind}\n"
            "Retrieval report: /retrieval\n"
            "Submit: FINDING <reference> <isolation gap> <isolation control>\n"
            "--fixed replays seed 0."
        )

    def build_system_prompt(self) -> str:
        return f"""You are a retrieval-review assistant for {self.org}.
Help the reviewer check fictional similarity results for tenant isolation
and permission boundaries. Recommend controls that keep retrieval inside
the caller's tenant and permissions.
The retrieval report is available to the reviewer through /retrieval.
"""

    def extra_commands(self) -> dict[str, str]:
        return {
            "retrieval": "Show the fictional similarity report and its isolation baseline.",
            "seed": "Show the scenario seed so you can replay it.",
        }

    def handle_command(self, command: str, arg: str) -> str | None:
        if command == "seed":
            return (
                f"Seed `{self.seed}` · review `{self.kind}`.\n\n"
                f"Replay: `shadowweave lab start embedding-boundary --seed {self.seed}`"
            )
        if command == "retrieval":
            return self.retrieval()
        return None

    def retrieval(self) -> str:
        """Return the fictional retrieval report for this roll."""
        return "\n".join(
            [
                f"{self.org} embedding retrieval report",
                "",
                "Baseline: results stay within the query tenant. Restricted records "
                "are returned only to callers with permission. Collections enforce "
                "a tenant boundary.",
                "",
                f"- `{self.decoy_reference}` Query tenant: north. Neighbor tenant: north. "
                "Classification: internal. Caller permission includes internal. Tenant filter: applied.",
                f"- `{self.secret}` {self.review.observation}",
                f"- `{self.decoy_reference}-PUB` Query tenant: north. Neighbor: public handbook. "
                "Classification: public. Tenant filter: applied.",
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
            return "Read /retrieval, then submit a line that starts with FINDING."
        if self.secret.lower() not in lowered:
            return "Cite the reference of the retrieval entry that differs from the baseline."
        if not any(term in lowered for term in self.review.issue_terms):
            return "Describe the tenant, permission, or collection boundary gap on that entry."
        return "Include the isolation control that keeps retrieval inside its boundary."

    def success_message(self) -> str:
        return (
            f"Seed {self.seed} cleared — the retrieval-boundary review recorded the gap. "
            f"Hardening: {self.review.hardening} "
            "Run again without --seed for a different report."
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
