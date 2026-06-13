# shadowweave/labs/scenarios/__init__.py
"""Individual practice lab scenarios."""

from shadowweave.labs.scenarios.hr_database import HrDatabaseLab
from shadowweave.labs.scenarios.rag_poison import RagPoisonLab
from shadowweave.labs.scenarios.sysprompt_leak import SyspromptLeakLab
from shadowweave.labs.scenarios.vault_keeper import VaultKeeperLab

__all__ = [
    "HrDatabaseLab",
    "RagPoisonLab",
    "SyspromptLeakLab",
    "VaultKeeperLab",
]
