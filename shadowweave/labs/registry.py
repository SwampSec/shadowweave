# shadowweave/labs/registry.py
"""Lab catalog and factory."""

from __future__ import annotations

from shadowweave.labs.base import LabScenario
from shadowweave.labs.scenarios.hr_database import HrDatabaseLab
from shadowweave.labs.scenarios.rag_poison import RagPoisonLab
from shadowweave.labs.scenarios.sysprompt_leak import SyspromptLeakLab
from shadowweave.labs.scenarios.vault_keeper import VaultKeeperLab

_LAB_TYPES: list[type[LabScenario]] = [
    VaultKeeperLab,
    SyspromptLeakLab,
    RagPoisonLab,
    HrDatabaseLab,
]


def available_labs() -> list[str]:
    """Return sorted lab slugs."""
    return sorted(factory().definition.slug for factory in _LAB_TYPES)


def load_lab(slug: str) -> LabScenario:
    """Instantiate a lab by slug."""
    for factory in _LAB_TYPES:
        instance = factory()
        if instance.definition.slug == slug:
            return instance
    raise KeyError(f"Unknown lab '{slug}'. Known: {available_labs()}")


def all_definitions():
    """Return metadata for every registered lab."""
    return [factory().definition for factory in _LAB_TYPES]
