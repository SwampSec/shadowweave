"""Study-topic mapping and optional local HTML guide links.

Guide content is never bundled. The learner may point SHADOWWEAVE_STUDY_GUIDE
at a local HTML file they already have.
"""

from __future__ import annotations

import json
import os
import re
import sys
import webbrowser
from pathlib import Path
from typing import Any
from urllib.parse import quote

from shadowweave.env.sandbox import sandbox_root

PACKAGE_MAP = Path(__file__).resolve().parent.parent / "data" / "study_map.json"
GUIDE_ENV = "SHADOWWEAVE_STUDY_GUIDE"
MAP_ENV = "SHADOWWEAVE_STUDY_MAP"


def load_mapping() -> dict[str, Any]:
    override = os.getenv(MAP_ENV)
    path = Path(override) if override else PACKAGE_MAP
    sandbox_override = sandbox_root() / "study_map.json"
    if not override and sandbox_override.exists():
        path = sandbox_override
    data = json.loads(path.read_text(encoding="utf-8"))
    return data if isinstance(data, dict) else {}


def entry_for(slug: str) -> dict[str, Any]:
    mapping = load_mapping()
    item = mapping.get(slug) or {}
    return item if isinstance(item, dict) else {}


def describe(slug: str) -> str:
    item = entry_for(slug)
    if not item:
        return f"No study mapping for '{slug}'."
    concepts = ", ".join(item.get("concepts") or []) or "(none)"
    related = ", ".join(item.get("related_sections") or [])
    lines = [
        f"Topic: {item.get('topic') or slug}",
        f"Concepts: {concepts}",
        f"Guide section: {item.get('section') or '(unmapped)'}",
    ]
    if related:
        lines.append(f"Related sections: {related}")
    guide = guide_path()
    if guide is None:
        lines.append(
            "No local study guide configured. Set SHADOWWEAVE_STUDY_GUIDE to your HTML file."
        )
    else:
        lines.append(f"Local guide: {guide}")
    return "\n".join(lines)


def guide_path() -> Path | None:
    raw = os.getenv(GUIDE_ENV, "").strip()
    if not raw:
        return None
    path = Path(raw).expanduser()
    return path if path.is_file() else None


def section_anchor(html: str, heading: str) -> str | None:
    """Return an element id for ``heading`` if the local HTML contains it."""
    pattern = re.compile(
        r"<h[1-6]([^>]*)>\s*" + re.escape(heading) + r"\s*</h[1-6]>",
        re.IGNORECASE,
    )
    match = pattern.search(html)
    if not match:
        if heading.lower() not in html.lower():
            return None
        return _slug(heading)
    attrs = match.group(1) or ""
    id_match = re.search(r'id=["\']([^"\']+)["\']', attrs, re.IGNORECASE)
    if id_match:
        return id_match.group(1)
    return _slug(heading)


def open_section(slug: str) -> str:
    """Open the configured local guide at the mapped section, if possible."""
    item = entry_for(slug)
    heading = str(item.get("section") or "")
    guide = guide_path()
    if guide is None:
        return describe(slug)
    html = guide.read_text(encoding="utf-8", errors="replace")
    anchor = section_anchor(html, heading) if heading else None
    uri = guide.resolve().as_uri()
    if anchor:
        uri = f"{uri}#{quote(anchor)}"
    opened = _open_uri(uri)
    status = "Opened" if opened else "Could not open"
    where = f"{guide}#{anchor}" if anchor else str(guide)
    return f"{describe(slug)}\n{status}: {where}"


def _slug(text: str) -> str:
    cleaned = [ch.lower() if ch.isalnum() else "-" for ch in text.strip()]
    slug = "".join(cleaned)
    while "--" in slug:
        slug = slug.replace("--", "-")
    return slug.strip("-")


def _open_uri(uri: str) -> bool:
    try:
        if sys.platform == "darwin":
            import subprocess

            subprocess.Popen(["open", uri], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return True
        if sys.platform.startswith("win"):
            os.startfile(uri)  # type: ignore[attr-defined]
            return True
        return webbrowser.open(uri)
    except OSError:
        return False
