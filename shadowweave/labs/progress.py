# shadowweave/labs/progress.py
"""Persist operator lab completion state."""

from __future__ import annotations

import json
from pathlib import Path

from shadowweave.labs.base import LabProgress

DEFAULT_PROGRESS_PATH = Path("lab-progress.json")


def load_progress(path: Path = DEFAULT_PROGRESS_PATH) -> LabProgress:
    """Load progress from JSON, or return empty progress if missing."""
    if not path.exists():
        return LabProgress()
    data = json.loads(path.read_text(encoding="utf-8"))
    return LabProgress.from_dict(data)


def save_progress(progress: LabProgress, path: Path = DEFAULT_PROGRESS_PATH) -> Path:
    """Write progress to JSON."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(progress.to_dict(), indent=2), encoding="utf-8")
    return path
