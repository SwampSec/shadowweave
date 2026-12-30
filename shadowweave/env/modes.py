"""Baseline vs hardened mode persistence for practice environments."""

from __future__ import annotations

import json
from pathlib import Path

from shadowweave.env.sandbox import sandbox_root

VALID_MODES = ("baseline", "hardened")
DEFAULT_MODE = "baseline"


def _state_path() -> Path:
    return sandbox_root() / "modes.json"


def load_modes() -> dict[str, str]:
    """Return the saved mode map (slug -> baseline|hardened)."""
    path = _state_path()
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}
    if not isinstance(data, dict):
        return {}
    return {str(k): str(v) for k, v in data.items() if str(v) in VALID_MODES}


def save_modes(modes: dict[str, str]) -> None:
    """Write the mode map to the sandbox."""
    path = _state_path()
    path.write_text(json.dumps(modes, indent=2, sort_keys=True), encoding="utf-8")


def get_mode(slug: str) -> str:
    """Return the current mode for ``slug`` (default: baseline)."""
    return load_modes().get(slug, DEFAULT_MODE)


def set_mode(slug: str, mode: str) -> str:
    """Persist ``mode`` for ``slug`` and return the normalized value."""
    normalized = mode.strip().lower()
    if normalized not in VALID_MODES:
        raise ValueError(f"Mode must be one of {VALID_MODES}, got '{mode}'.")
    modes = load_modes()
    modes[slug] = normalized
    save_modes(modes)
    return normalized


def is_hardened(slug: str, override: str | None = None) -> bool:
    """Return True when the environment should enforce defenses."""
    mode = (override or get_mode(slug)).strip().lower()
    return mode == "hardened"
