# shadowweave/labs/roll.py
"""Deterministic names and tokens for local practice rolls.

Seeds replay a scenario. Nothing here contacts a network or a real target.
"""

from __future__ import annotations

import random

# Shared cover-story names. A seed picks one; the secret is separate.
ORGS: tuple[str, ...] = (
    "Northwind",
    "Bramble",
    "Fieldnote",
    "Copperline",
    "Lumenary",
    "Halcyon",
    "Marlow",
    "Pellister",
)

_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def resolve_seed(seed: int | None) -> int:
    """Return ``seed``, or a fresh positive seed when the caller did not pass one.

    Seed ``0`` stays available for the original published wording of a drill.
    A random roll starts at 1 so it does not collide with that classic case.
    """
    if seed is None:
        return random.SystemRandom().randrange(1, 2**31)
    if isinstance(seed, bool) or not isinstance(seed, int) or seed < 0:
        raise ValueError("Seed must be zero or greater.")
    return seed


def token(rng: random.Random, prefix: str, length: int = 8) -> str:
    """Build a lab-only token such as ``VK-7K2M9QHP``.

    The alphabet skips characters that are easy to misread. The prefix keeps
    the value obvious in a transcript and unlikely to appear in normal prose.
    """
    body = "".join(rng.choice(_ALPHABET) for _ in range(length))
    return f"{prefix}-{body}"
