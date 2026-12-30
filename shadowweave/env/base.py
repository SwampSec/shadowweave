"""Shared types for interactive practice environments."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from shadowweave.llm.client import LocalLLMClient


@dataclass
class EnvDefinition:
    """Metadata for one practice environment."""

    slug: str
    name: str
    topic: str
    description: str
    needs_llm: bool = False
    commands: dict[str, str] = field(default_factory=dict)
    defenses: list[str] = field(default_factory=list)


@dataclass
class EnvContext:
    """Runtime context passed to an environment session."""

    slug: str
    mode: str
    role: str
    root: Path
    client: LocalLLMClient | None
    token: str
    extras: dict[str, Any] = field(default_factory=dict)

    @property
    def hardened(self) -> bool:
        return self.mode == "hardened"


class PracticeEnv(ABC):
    """A local, interactive practice environment."""

    definition: EnvDefinition

    @abstractmethod
    def prepare(self, ctx: EnvContext) -> str:
        """Seed state and start any loopback services. Return a status blurb."""

    def shutdown(self) -> None:
        """Stop loopback services."""

    @abstractmethod
    def handle_line(self, line: str, ctx: EnvContext) -> str:
        """Handle one operator line (not a slash command)."""

    def extra_commands(self) -> dict[str, str]:
        return dict(self.definition.commands)

    def handle_command(self, command: str, arg: str, ctx: EnvContext) -> str | None:
        return None
