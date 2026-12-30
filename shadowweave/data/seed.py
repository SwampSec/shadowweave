"""Copy packaged synthetic fixtures into the lab sandbox."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

from shadowweave.env.sandbox import env_dir, sandbox_root

PACKAGE_DATA = Path(__file__).resolve().parent / "synthetic"


def synthetic_root() -> Path:
    """Return the packaged synthetic data directory."""
    return PACKAGE_DATA


def seed_root() -> Path:
    """Ensure the sandbox exists and return it."""
    return sandbox_root()


def seed_environment(slug: str, *, force: bool = False) -> Path:
    """Seed one environment directory from packaged fixtures."""
    dest = env_dir(slug)
    marker = dest / ".seeded"
    if marker.exists() and not force:
        return dest
    source = PACKAGE_DATA / slug
    if source.exists():
        if force and dest.exists():
            for child in dest.iterdir():
                if child.name == ".seeded":
                    continue
                if child.is_dir():
                    shutil.rmtree(child)
                else:
                    child.unlink()
        _copy_tree(source, dest)
    marker.write_text("ok\n", encoding="utf-8")
    return dest


def _copy_tree(source: Path, dest: Path) -> None:
    dest.mkdir(parents=True, exist_ok=True)
    for path in source.rglob("*"):
        rel = path.relative_to(source)
        target = dest / rel
        if path.is_dir():
            target.mkdir(parents=True, exist_ok=True)
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, target)


def write_json(path: Path, data: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")
