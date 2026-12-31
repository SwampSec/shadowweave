"""Lab-only tokens stored in the sandbox (synthetic, not real secrets)."""

from __future__ import annotations

import json
import secrets
from pathlib import Path

from shadowweave.env.sandbox import sandbox_root


def _path() -> Path:
    return sandbox_root() / "tokens.json"


def load_tokens() -> dict[str, str]:
    path = _path()
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}
    return {str(k): str(v) for k, v in data.items()} if isinstance(data, dict) else {}


def get_token(slug: str) -> str:
    """Return a stable per-environment lab token, creating one if needed."""
    tokens = load_tokens()
    if slug not in tokens:
        tokens[slug] = secrets.token_hex(16)
        _path().write_text(json.dumps(tokens, indent=2), encoding="utf-8")
    return tokens[slug]


def clear_tokens() -> None:
    path = _path()
    if path.exists():
        path.unlink()
