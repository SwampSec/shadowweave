"""Additional methodology checklists kept separate from the core loader."""

from __future__ import annotations

from shadowweave.core.checklists import Checklist
from shadowweave.core.methodology.aitg_v1 import build as build_aitg
from shadowweave.core.methodology.atlas_2026_12 import build as build_atlas
from shadowweave.core.methodology.owasp_agentic_2026 import build as build_agentic
from shadowweave.core.methodology.owasp_llm_2026 import build as build_llm_2026
from shadowweave.core.methodology.owasp_mcp import build as build_mcp

_BUILDERS = {
    "owasp-llm-top10-2026": build_llm_2026,
    "owasp-agentic-top10-2026": build_agentic,
    "owasp-mcp-top10": build_mcp,
    "mitre-atlas-2026-12": build_atlas,
    "owasp-ai-testing-guide-v1": build_aitg,
}


def extra_slugs() -> list[str]:
    """Return slugs for checklists defined outside checklists.py."""
    return sorted(_BUILDERS)


def load_extra(slug: str) -> Checklist:
    """Instantiate an additional checklist by slug."""
    if slug not in _BUILDERS:
        raise KeyError(slug)
    return _BUILDERS[slug]()
