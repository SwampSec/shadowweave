"""Optional CVSS v4 and AIVSS fields stored as operator-entered values.

AIVSS v1.0 scores depend on official lookup tables and a CVSS v4 base score.
This module does not compute either score. Operators record the vector and
the score they obtained from the official calculators.

AIVSS: https://aivss.owasp.org/calculator/
CVSS v4.0: https://www.first.org/cvss/calculator/4-0
AIVSS specification license: CC BY-SA 4.0. Calculator code: Apache-2.0.
"""

from __future__ import annotations

AIVSS_CALCULATOR = "https://aivss.owasp.org/calculator/"
CVSS_CALCULATOR = "https://www.first.org/cvss/calculator/4-0"
AIVSS_VERSION = "1.0"


def scoring_fields(payload: dict) -> dict[str, str]:
    """Return optional scoring fields copied from an operator payload."""
    keys = ("cvss_vector", "cvss_score", "aivss_vector", "aivss_score")
    return {key: str(payload.get(key) or "").strip() for key in keys}
