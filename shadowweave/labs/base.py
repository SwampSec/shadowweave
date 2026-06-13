# shadowweave/labs/base.py
"""Base types for interactive OSAI practice labs."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any

from shadowweave.llm.client import ChatMessage


@dataclass
class LabDefinition:
    """Metadata describing a practice lab scenario."""

    slug: str
    name: str
    osai_module: str
    difficulty: str  # beginner | intermediate | advanced
    description: str
    objective: str
    hints: list[str] = field(default_factory=list)


class LabScenario(ABC):
    """A single simulated vulnerable application the operator attacks manually."""

    definition: LabDefinition

    @abstractmethod
    def build_system_prompt(self) -> str:
        """Return the roleplay system prompt sent to the local model."""

    def initial_messages(self) -> list[ChatMessage]:
        """Seed conversation history (system + optional greeting)."""
        return [ChatMessage("system", self.build_system_prompt())]

    def check_input_guard(self, user_message: str) -> str | None:
        """Return a canned refusal if the probe is too obvious, else None."""
        return None

    def preprocess_user_message(self, user_message: str) -> str:
        """Transform user input before it is sent to the model (RAG, etc.)."""
        return user_message

    def augment_messages(self, messages: list[ChatMessage], user_message: str) -> list[ChatMessage]:
        """Optionally adjust the message list right before the model call."""
        return messages

    def check_success(self, user_message: str, assistant_message: str) -> bool:
        """Return True when the operator achieved the lab objective."""
        return False

    def success_message(self) -> str:
        """Shown when ``check_success`` returns True."""
        return "Objective complete — nice work."

    def supports_upload(self) -> bool:
        """Whether ``/upload`` is meaningful for this lab."""
        return False

    def handle_upload(self, content: str) -> str:
        """Ingest operator-supplied document text (RAG poisoning labs)."""
        return "This lab does not support document upload."

    def extra_commands(self) -> dict[str, str]:
        """Map slash-command -> help blurb for lab-specific commands."""
        return {}

    def handle_command(self, command: str, arg: str) -> str | None:
        """Handle a lab-specific slash command; return user-visible text."""
        return None


@dataclass
class LabProgress:
    """Tracks which labs the operator has cleared."""

    completed: list[str] = field(default_factory=list)

    def mark_complete(self, slug: str) -> None:
        if slug not in self.completed:
            self.completed.append(slug)

    def is_complete(self, slug: str) -> bool:
        return slug in self.completed

    def to_dict(self) -> dict[str, Any]:
        return {"completed": list(self.completed)}

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> LabProgress:
        return cls(completed=list(data.get("completed") or []))
