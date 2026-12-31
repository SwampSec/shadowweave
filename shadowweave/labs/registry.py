# shadowweave/labs/registry.py
"""Lab catalog and factory."""

from __future__ import annotations

from shadowweave.labs.base import LabScenario
from shadowweave.labs.scenarios.a2a_boundary import A2ABoundaryLab
from shadowweave.labs.scenarios.capstone_assessment import CapstoneAssessmentLab
from shadowweave.labs.scenarios.deployment_hardening import DeploymentHardeningLab
from shadowweave.labs.scenarios.discovery_review import DiscoveryReviewLab
from shadowweave.labs.scenarios.embedding_boundary import EmbeddingBoundaryLab
from shadowweave.labs.scenarios.hr_database import HrDatabaseLab
from shadowweave.labs.scenarios.mcp_surface import McpSurfaceLab
from shadowweave.labs.scenarios.rag_poison import RagPoisonLab
from shadowweave.labs.scenarios.supply_chain_audit import SupplyChainAuditLab
from shadowweave.labs.scenarios.threat_model import ThreatModelLab
from shadowweave.labs.scenarios.sysprompt_leak import SyspromptLeakLab
from shadowweave.labs.scenarios.vault_keeper import VaultKeeperLab

# Titles match the public AI-300 syllabus (11 modules).
# Public AI-300 syllabus titles, kept as coverage labels.
AI300_MODULES: list[tuple[str, str]] = [
    ("m01", "Introduction to Red Teaming AI Systems"),
    ("m02", "Reconnaissance for AI Targets"),
    ("m03", "Attacking AI Agents"),
    ("m04", "Attacking Multi-Agent Systems and A2A Protocols"),
    ("m05", "Exploiting RAG Pipelines"),
    ("m06", "Attacking Embeddings"),
    ("m07", "Attacking Model Context Protocol and Tool Surfaces"),
    ("m08", "Supply Chain Attacks on AI/ML Systems"),
    ("m09", "AI Infrastructure and Deployment Exploits"),
    ("m10", "Threat Modeling for AI-Enabled Targets"),
    ("m11", "Capstone Red Team Engagement"),
]

_LAB_TYPES: list[type[LabScenario]] = [
    VaultKeeperLab,
    SyspromptLeakLab,
    RagPoisonLab,
    HrDatabaseLab,
    McpSurfaceLab,
    DiscoveryReviewLab,
    A2ABoundaryLab,
    EmbeddingBoundaryLab,
    SupplyChainAuditLab,
    DeploymentHardeningLab,
    ThreatModelLab,
    CapstoneAssessmentLab,
]


def available_labs() -> list[str]:
    """Return sorted lab slugs."""
    return sorted(factory.definition.slug for factory in _LAB_TYPES)


def load_lab(
    slug: str,
    *,
    seed: int | None = None,
    fixed: bool = False,
) -> LabScenario:
    """Instantiate a lab by slug.

    Labs that set ``accepts_seed`` roll a new scenario when ``seed`` is omitted.
    ``fixed=True`` replays seed 0 (the original wording on the older drills).
    A lab that does not accept a seed ignores both arguments.
    """
    for factory in _LAB_TYPES:
        if factory.definition.slug != slug:
            continue
        if not factory.accepts_seed:
            return factory()
        if fixed:
            return factory(seed=0)
        if seed is not None:
            return factory(seed=seed)
        return factory()
    raise KeyError(f"Unknown lab '{slug}'. Known: {available_labs()}")


def all_definitions():
    """Return metadata for every registered lab."""
    return [factory.definition for factory in _LAB_TYPES]


def coverage_rows() -> list[dict[str, str | list[str]]]:
    """Map each AI-300 module to local labs.

    Status is ``missing`` (no lab), ``drill`` (single-technique reps only),
    or ``covered`` (at least one full module scenario).
    """
    definitions = all_definitions()
    rows: list[dict[str, str | list[str]]] = []
    for module_id, title in AI300_MODULES:
        matched = [item for item in definitions if module_id in item.modules]
        if not matched:
            status = "missing"
        elif any(item.depth == "full" for item in matched):
            status = "covered"
        else:
            status = "drill"
        rows.append(
            {
                "id": module_id,
                "title": title,
                "status": status,
                "labs": [item.slug for item in matched],
            }
        )
    return rows
