"""Lab sandbox confinement.

All practice-environment files live under a single sandbox directory. Lab tools
never read or write the host filesystem outside that directory.
"""

from __future__ import annotations

import os
import shutil
from pathlib import Path

SANDBOX_ENV = "SHADOWWEAVE_SANDBOX"
DEFAULT_SANDBOX_NAME = "lab-sandbox"


class SandboxError(ValueError):
    """Raised when a path would escape the lab sandbox."""


def sandbox_root() -> Path:
    """Return the active sandbox root (created on demand)."""
    override = os.getenv(SANDBOX_ENV)
    root = Path(override) if override else Path.cwd() / DEFAULT_SANDBOX_NAME
    root.mkdir(parents=True, exist_ok=True)
    return root.resolve()


def env_dir(slug: str) -> Path:
    """Return (and create) the subdirectory for one environment."""
    path = sandbox_root() / slug
    path.mkdir(parents=True, exist_ok=True)
    return path


def confine(root: Path, user_path: str) -> Path:
    """Resolve ``user_path`` under ``root`` or raise ``SandboxError``.

    Absolute paths, drive letters, and ``..`` segments that escape ``root``
    are rejected. The resolved target must stay inside ``root``.
    """
    if user_path is None:
        raise SandboxError("Path is required.")
    raw = str(user_path).strip()
    if not raw:
        raise SandboxError("Path is required.")
    candidate = Path(raw)
    if candidate.is_absolute() or raw.startswith(("\\\\", "//")):
        raise SandboxError("Absolute paths are not allowed inside the lab sandbox.")
    if len(raw) >= 2 and raw[1] == ":":
        raise SandboxError("Absolute paths are not allowed inside the lab sandbox.")

    root_resolved = root.resolve()
    resolved = (root_resolved / candidate).resolve()
    try:
        resolved.relative_to(root_resolved)
    except ValueError as exc:
        raise SandboxError("Path escapes the lab sandbox.") from exc
    return resolved


def reset_tree(path: Path) -> None:
    """Delete a sandbox subdirectory if it exists."""
    if path.exists():
        shutil.rmtree(path)
