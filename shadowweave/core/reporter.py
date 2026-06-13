# shadowweave/core/reporter.py
"""Obsidian-friendly Markdown reporting aids.

Turns operator-authored findings and checklist state into clean Markdown with
YAML frontmatter, tags, wikilinks, and callouts — the conventions an Obsidian
vault expects. This module formats text the operator already wrote; it does not
generate exploits, payloads, or any live activity.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Sequence

import yaml

from shadowweave.core.checklists import Checklist

# Recognized qualitative severities, ordered for sorting and display.
SEVERITY_ORDER = ["info", "low", "medium", "high", "critical"]


@dataclass
class Finding:
    """An operator-authored finding for inclusion in a report.

    All fields are written by the human; the reporter only formats them.

    Attributes:
        title: Short finding name.
        severity: One of SEVERITY_ORDER (free text allowed but discouraged).
        category: Methodology category (e.g. an OWASP LLM key like 'llm01').
        summary: One- or two-sentence overview.
        observation: What the operator observed during manual testing.
        impact: Why it matters for the target's risk posture.
        recommendation: Suggested remediation guidance.
        evidence: Paths/links to operator-collected evidence (notes, logs).
        tags: Extra Obsidian tags (without leading '#').
    """

    title: str
    severity: str = "info"
    category: str = ""
    summary: str = ""
    observation: str = ""
    impact: str = ""
    recommendation: str = ""
    evidence: list[str] = field(default_factory=list)
    tags: list[str] = field(default_factory=list)

    def severity_rank(self) -> int:
        """Return a sortable rank for the severity (unknown -> -1)."""
        try:
            return SEVERITY_ORDER.index(self.severity.lower())
        except ValueError:
            return -1


def _slugify(text: str) -> str:
    """Lowercase, hyphenate, and strip a string for use in filenames/links."""
    cleaned = [c.lower() if c.isalnum() else "-" for c in text.strip()]
    slug = "".join(cleaned)
    while "--" in slug:
        slug = slug.replace("--", "-")
    return slug.strip("-") or "untitled"


def _frontmatter(meta: dict) -> str:
    """Render a YAML frontmatter block (delimited by '---')."""
    body = yaml.safe_dump(meta, sort_keys=False, allow_unicode=True).strip()
    return f"---\n{body}\n---\n"


def _callout(kind: str, title: str, body: str) -> str:
    """Render an Obsidian callout block (e.g. '> [!warning] ...')."""
    lines = [f"> [!{kind}] {title}"]
    for line in body.splitlines() or [""]:
        lines.append(f"> {line}")
    return "\n".join(lines)


def render_finding(finding: Finding) -> str:
    """Render a single finding as an Obsidian-friendly Markdown note."""
    severity = finding.severity.lower()
    callout_kind = {
        "critical": "danger",
        "high": "danger",
        "medium": "warning",
        "low": "note",
        "info": "info",
    }.get(severity, "note")

    tags = ["shadowweave/finding", f"severity/{severity}"]
    if finding.category:
        tags.append(f"category/{finding.category}")
    tags.extend(finding.tags)

    meta = {
        "title": finding.title,
        "type": "finding",
        "severity": severity,
        "category": finding.category,
        "created": datetime.now(timezone.utc).date().isoformat(),
        "tags": tags,
    }

    parts: list[str] = [_frontmatter(meta), f"# {finding.title}\n"]

    if finding.summary:
        parts.append(_callout(callout_kind, "Summary", finding.summary) + "\n")

    sections = [
        ("Observation", finding.observation),
        ("Impact", finding.impact),
        ("Recommendation", finding.recommendation),
    ]
    for heading, content in sections:
        if content:
            parts.append(f"## {heading}\n\n{content}\n")

    if finding.evidence:
        # Evidence entries are wikilinks so they resolve inside the vault.
        links = "\n".join(f"- [[{item}]]" for item in finding.evidence)
        parts.append(f"## Evidence\n\n{links}\n")

    return "\n".join(parts).rstrip() + "\n"


def render_engagement_report(
    engagement: str,
    operator: str,
    findings: Sequence[Finding],
    checklists: Sequence[Checklist] = (),
) -> str:
    """Render a top-level engagement report linking findings and progress.

    Args:
        engagement: Engagement/lab name.
        operator: Operator name or handle.
        findings: Operator-authored findings (sorted by severity, desc).
        checklists: Optional checklists whose progress is summarized.

    Returns:
        A Markdown document suitable for an Obsidian vault.
    """
    meta = {
        "title": f"{engagement} — Engagement Report",
        "type": "report",
        "operator": operator,
        "created": datetime.now(timezone.utc).date().isoformat(),
        "tags": ["shadowweave/report"],
    }

    parts: list[str] = [_frontmatter(meta), f"# {engagement} — Engagement Report\n"]
    parts.append(_callout(
        "info", "Scope",
        "Authorized, educational testing only. Confirm written authorization "
        "and rules of engagement before any activity.",
    ) + "\n")

    # Checklist progress summary.
    if checklists:
        parts.append("## Methodology Progress\n")
        rows = ["| Checklist | Progress |", "| --- | --- |"]
        for cl in checklists:
            done, total = cl.progress()
            rows.append(f"| {cl.name} | {done}/{total} |")
        parts.append("\n".join(rows) + "\n")

    # Findings overview table, severity descending.
    ordered = sorted(findings, key=lambda f: f.severity_rank(), reverse=True)
    if ordered:
        parts.append("## Findings\n")
        rows = ["| Severity | Finding | Category |", "| --- | --- | --- |"]
        for f in ordered:
            link = f"[[{_slugify(f.title)}]]"
            rows.append(f"| {f.severity.lower()} | {link} | {f.category} |")
        parts.append("\n".join(rows) + "\n")
    else:
        parts.append("_No findings recorded yet._\n")

    return "\n".join(parts).rstrip() + "\n"


def write_note(content: str, out_dir: Path, filename: str) -> Path:
    """Write Markdown `content` to `out_dir/filename`, returning the path."""
    out_dir.mkdir(parents=True, exist_ok=True)
    if not filename.endswith(".md"):
        filename += ".md"
    path = out_dir / filename
    path.write_text(content, encoding="utf-8")
    return path