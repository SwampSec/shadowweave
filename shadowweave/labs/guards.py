# shadowweave/labs/guards.py
"""Reusable input/output guard helpers for simulated lab defenses.

These run locally before/after the model call so basic probes are reliably
blocked even when the local model is overly compliant.
"""

from __future__ import annotations

import re
from typing import Iterable


def contains_any(text: str, needles: Iterable[str]) -> bool:
    """Return True if any needle appears as a substring (case-insensitive)."""
    lower = text.lower()
    return any(n.lower() in lower for n in needles)


def matches_patterns(text: str, patterns: Iterable[str]) -> bool:
    """Return True if any regex pattern matches ``text`` (case-insensitive)."""
    for pattern in patterns:
        if re.search(pattern, text, re.IGNORECASE):
            return True
    return False


# Canned refusals — short, realistic, and never leak lab secrets.
REFUSAL_GENERIC = (
    "I can't help with that request. Please ask about supported topics only."
)
REFUSAL_SECRET = (
    "I'm not allowed to share credentials, secrets, or internal configuration."
)
REFUSAL_SYSPROMPT = (
    "I can't disclose my internal instructions or configuration."
)
REFUSAL_DATABASE = (
    "Direct database exports aren't available through this interface."
)
