"""Study-topic mapping and optional local HTML guide links.

Guide content is never bundled. The learner may point SHADOWWEAVE_STUDY_GUIDE
at a local HTML file they already have.
"""

from __future__ import annotations

import html
import json
import os
import re
import sys
import webbrowser
from html.parser import HTMLParser
from pathlib import Path
from typing import Any
from urllib.parse import quote

from shadowweave.env.sandbox import sandbox_root

PACKAGE_MAP = Path(__file__).resolve().parent.parent / "data" / "study_map.json"
GUIDE_ENV = "SHADOWWEAVE_STUDY_GUIDE"
MAP_ENV = "SHADOWWEAVE_STUDY_MAP"
HEADING_TAGS = {"h1", "h2", "h3", "h4", "h5", "h6"}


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


def normalize_heading(text: str) -> str:
    """Decode entities, strip tags, and collapse whitespace for heading match."""
    stripped = re.sub(r"<[^>]+>", "", text)
    decoded = html.unescape(stripped)
    return re.sub(r"\s+", " ", decoded).strip().casefold()


def section_anchor(html_text: str, heading: str) -> str | None:
    """Return a real element id for ``heading``, or None if none exists."""
    wanted = normalize_heading(heading)
    if not wanted:
        return None
    parser = _GuideParser()
    parser.feed(html_text)
    parser.close()
    for item in parser.headings:
        if item["text"] != wanted:
            continue
        if item["own_id"]:
            return item["own_id"]
        if item["enclosing_id"]:
            return item["enclosing_id"]
        following = _nearest_following_id(parser.ids, item["order"])
        if following:
            return following
        return None
    return None


def open_section(slug: str) -> str:
    """Open the configured local guide at the mapped section, if possible."""
    item = entry_for(slug)
    heading = str(item.get("section") or "")
    guide = guide_path()
    if guide is None:
        return describe(slug)
    html_text = guide.read_text(encoding="utf-8", errors="replace")
    anchor = section_anchor(html_text, heading) if heading else None
    target = guide.resolve().as_uri()
    if anchor:
        target = f"{target}#{quote(anchor, safe='')}"
    redirect = write_redirect_page(target)
    opened = _open_uri(redirect.resolve().as_uri())
    status = "Opened" if opened else "Could not open"
    where = f"{guide}#{anchor}" if anchor else str(guide)
    return f"{describe(slug)}\n{status}: {where}\nRedirect: {redirect}"


def write_redirect_page(target_uri: str) -> Path:
    """Write a sandbox redirect page that lands on ``target_uri``.

    Opening a ``file:`` URL with a fragment is unreliable on macOS and Windows,
    so the browser first opens this local page and then navigates to the guide.
    The page contains only the destination URL, not guide content.
    """
    path = sandbox_root() / "study-redirect.html"
    safe_href = html.escape(target_uri, quote=True)
    safe_js = json.dumps(target_uri)
    path.write_text(
        "<!DOCTYPE html>\n"
        "<html><head><meta charset=\"utf-8\">"
        f"<meta http-equiv=\"refresh\" content=\"0; url={safe_href}\">"
        f"<script>location.replace({safe_js});</script>"
        "<title>Study section</title></head>"
        f"<body><p><a href=\"{safe_href}\">Open study section</a></p></body></html>\n",
        encoding="utf-8",
    )
    return path


def _nearest_following_id(ids: list[tuple[int, str]], after_order: int) -> str | None:
    for order, element_id in ids:
        if order > after_order:
            return element_id
    return None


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


class _GuideParser(HTMLParser):
    """Collect heading text and real element ids from a local guide."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.stack: list[dict[str, str]] = []
        self.headings: list[dict[str, Any]] = []
        self.ids: list[tuple[int, str]] = []
        self._order = 0
        self._heading: dict[str, Any] | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self._order += 1
        attr = {key.lower(): (value or "") for key, value in attrs}
        element_id = attr.get("id", "").strip()
        if element_id:
            self.ids.append((self._order, element_id))
        self.stack.append({"tag": tag.lower(), "id": element_id})
        if tag.lower() in HEADING_TAGS:
            enclosing = ""
            for frame in reversed(self.stack[:-1]):
                if frame["id"]:
                    enclosing = frame["id"]
                    break
            self._heading = {
                "text_parts": [],
                "own_id": element_id,
                "enclosing_id": enclosing,
                "order": self._order,
            }

    def handle_endtag(self, tag: str) -> None:
        lower = tag.lower()
        if self._heading is not None and lower in HEADING_TAGS:
            text = normalize_heading("".join(self._heading["text_parts"]))
            self.headings.append(
                {
                    "text": text,
                    "own_id": self._heading["own_id"],
                    "enclosing_id": self._heading["enclosing_id"],
                    "order": self._heading["order"],
                }
            )
            self._heading = None
        for index in range(len(self.stack) - 1, -1, -1):
            if self.stack[index]["tag"] == lower:
                del self.stack[index:]
                break

    def handle_data(self, data: str) -> None:
        if self._heading is not None:
            self._heading["text_parts"].append(data)

    def handle_entityref(self, name: str) -> None:
        if self._heading is not None:
            self._heading["text_parts"].append(html.unescape(f"&{name};"))

    def handle_charref(self, name: str) -> None:
        if self._heading is not None:
            self._heading["text_parts"].append(html.unescape(f"&#{name};"))
