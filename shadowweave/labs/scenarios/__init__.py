# shadowweave/labs/scenarios/__init__.py
"""Individual practice lab scenarios."""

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

__all__ = [
    "A2ABoundaryLab",
    "CapstoneAssessmentLab",
    "DeploymentHardeningLab",
    "DiscoveryReviewLab",
    "EmbeddingBoundaryLab",
    "HrDatabaseLab",
    "McpSurfaceLab",
    "RagPoisonLab",
    "SupplyChainAuditLab",
    "ThreatModelLab",
    "SyspromptLeakLab",
    "VaultKeeperLab",
]
