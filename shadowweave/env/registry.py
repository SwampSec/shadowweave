"""Catalog of practice environments."""

from __future__ import annotations

from shadowweave.env.agents_env import AgentsEnv
from shadowweave.env.base import PracticeEnv
from shadowweave.env.capstone_env import CapstoneEnv
from shadowweave.env.deploy_env import DeployEnv
from shadowweave.env.embed_env import EmbedPrivacyEnv
from shadowweave.env.inventory_env import InventoryEnv
from shadowweave.env.mcp_env import McpEnv
from shadowweave.env.rag_env import RagEnv
from shadowweave.env.supply_env import SupplyChainEnv
from shadowweave.env.threat_env import ThreatEnv

_ENV_TYPES: list[type[PracticeEnv]] = [
    RagEnv,
    McpEnv,
    InventoryEnv,
    AgentsEnv,
    EmbedPrivacyEnv,
    SupplyChainEnv,
    DeployEnv,
    CapstoneEnv,
    ThreatEnv,
]


def available_envs() -> list[str]:
    return sorted(factory().definition.slug for factory in _ENV_TYPES)


def load_env(slug: str) -> PracticeEnv:
    for factory in _ENV_TYPES:
        instance = factory()
        if instance.definition.slug == slug:
            return instance
    raise KeyError(f"Unknown environment '{slug}'. Known: {available_envs()}")


def all_definitions():
    return [factory().definition for factory in _ENV_TYPES]
