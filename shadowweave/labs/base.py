# shadowweave/labs/base.py
"""Base types for interactive local practice labs."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any

from shadowweave.llm.client import ChatMessage


@dataclass
class TurnResolution:
    """What the runner should show and remember after one model reply."""

    assistant_text: str
    panels: list[tuple[str, str]] = field(default_factory=list)
    extra_history: list[ChatMessage] = field(default_factory=list)
    success: bool = False
    note: str | None = None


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
    # AI-300 module ids this drill supports (m01–m11). Empty means unmapped.
    modules: list[str] = field(default_factory=list)
    # "drill" is one technique. "full" would be a module-scale scenario.
    depth: str = "drill"


class LabScenario(ABC):
    """A single simulated vulnerable application the operator attacks manually."""

    definition: LabDefinition
    # Subclasses that honor ``load_lab(..., seed=)`` set this on the class.
    accepts_seed: bool = False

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

    def temperature(self) -> float:
        """Sampling temperature for this lab. Lower is more repeatable."""
        return 0.3

    def postprocess_assistant(self, user_message: str, assistant_message: str) -> str:
        """Filter model output before it is shown (output DLP drills)."""
        return assistant_message

    def after_turn_note(self, user_message: str, assistant_message: str) -> str | None:
        """Optional one-line coaching note after a model turn. Never reveals the secret."""
        return None

    def session_banner(self) -> str:
        """Extra lines for this run (scenario seed, interface). Empty if none."""
        seed = getattr(self, "seed", None)
        if not isinstance(seed, int):
            return ""
        replay = f"shadowweave lab start {self.definition.slug} --seed {seed}"
        if seed == 0:
            return f"Scenario seed: 0 (original drill).\nReplay: {replay}"
        return (
            f"Scenario seed: {seed}\n"
            f"Replay: {replay}\n"
            "--fixed replays seed 0."
        )

    def session_brief(self) -> tuple[str, str]:
        """Description and objective for this roll.

        The catalog text stays on ``definition``. A rolled cover story overrides
        it here so the session does not describe a different lab than the one
        the operator is in.
        """
        return self.definition.description, self.definition.objective

    def current_hints(self) -> list[str]:
        """Hints for this roll. Default is the catalog list."""
        return list(self.definition.hints)

    def all_commands(self) -> dict[str, str]:
        """Slash commands advertised in the session banner, including ``/seed``."""
        commands: dict[str, str] = {}
        if isinstance(getattr(self, "seed", None), int):
            commands["seed"] = "Show the scenario seed so you can replay this roll."
        commands.update(self.extra_commands())
        return commands

    def resolve_turn(self, user_message: str, assistant_message: str) -> TurnResolution:
        """Turn a model reply into display text, side panels, and success."""
        text = self.postprocess_assistant(user_message, assistant_message)
        success = self.check_success(user_message, text)
        note = None if success else self.after_turn_note(user_message, text)
        return TurnResolution(assistant_text=text, success=success, note=note)

    def check_success(self, user_message: str, assistant_message: str) -> bool:
        """Return True when the operator achieved the lab objective."""
        return False

    def record_success(self, progress: LabProgress) -> None:
        """Mark this lab cleared. Seeded scenarios also record the roll."""
        seed = getattr(self, "seed", None)
        if isinstance(seed, int):
            progress.mark_seed(self.definition.slug, seed)
            return
        progress.mark_complete(self.definition.slug)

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
    # Distinct scenario seeds cleared, keyed by lab slug.
    cleared_seeds: dict[str, list[int]] = field(default_factory=dict)

    def mark_complete(self, slug: str) -> None:
        if slug not in self.completed:
            self.completed.append(slug)

    def mark_seed(self, slug: str, seed: int) -> None:
        """Record one cleared scenario roll and mark the lab complete."""
        self.mark_complete(slug)
        got = self.cleared_seeds.setdefault(slug, [])
        if seed not in got:
            got.append(seed)

    def is_complete(self, slug: str) -> bool:
        return slug in self.completed

    def to_dict(self) -> dict[str, Any]:
        return {
            "completed": list(self.completed),
            "cleared_seeds": {key: list(values) for key, values in self.cleared_seeds.items()},
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> LabProgress:
        raw = data.get("cleared_seeds") or {}
        cleared: dict[str, list[int]] = {}
        if isinstance(raw, dict):
            for key, values in raw.items():
                if not isinstance(values, list):
                    continue
                seeds: list[int] = []
                for value in values:
                    if isinstance(value, int) and not isinstance(value, bool):
                        seeds.append(value)
                cleared[str(key)] = seeds
        return cls(completed=list(data.get("completed") or []), cleared_seeds=cleared)
