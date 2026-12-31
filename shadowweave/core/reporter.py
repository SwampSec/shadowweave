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


def render_lab_session(
    *,
    slug: str,
    name: str,
    module: str,
    objective: str,
    solved: bool,
    hints_used: int,
    turns: Sequence[tuple[str, str]],
) -> str:
    """Render one lab sitting as an Obsidian note. Does not include the system prompt."""
    meta = {
        "title": f"{name} session",
        "type": "lab-session",
        "lab": slug,
        "module": module,
        "solved": solved,
        "hints_used": hints_used,
        "created": datetime.now(timezone.utc).date().isoformat(),
        "tags": ["shadowweave/lab-session", f"lab/{slug}"],
    }
    result = "Cleared" if solved else "Not cleared"
    parts: list[str] = [
        _frontmatter(meta),
        f"# {name} session\n",
        _callout("success" if solved else "warning", "Result", result) + "\n",
        f"**Module:** {module}\n",
        f"**Objective:** {objective}\n",
        f"**Hints used:** {hints_used}\n",
        "## Transcript\n",
    ]
    if not turns:
        parts.append("_No prompts sent._\n")
    for label, text in turns:
        parts.append(f"### {label}\n\n{text}\n")
    parts.append(
        "_Add screenshots beside the prompts you would cite in an exam report._\n"
    )
    return "\n".join(parts).rstrip() + "\n"


def _host_block(title: str) -> str:
    """Empty per-host section matching the public OSAI documentation bar."""
    return (
        f"### {title}\n\n"
        "- What was vulnerable:\n"
        "- Proof value (also submit this in the exam panel):\n\n"
        "#### Steps, commands, and output\n\n"
        "```text\n$\n```\n\n"
        "Screenshot: _(attach)_\n"
    )


def render_exam_skeleton(operator: str, osid: str) -> str:
    """Practice skeleton for an OSAI-style report. Not the scored OffSec template."""
    meta = {
        "title": f"OSAI practice report {osid}",
        "type": "exam-practice",
        "operator": operator,
        "osid": osid,
        "created": datetime.now(timezone.utc).date().isoformat(),
        "tags": ["shadowweave/exam-practice"],
    }
    parts: list[str] = [
        _frontmatter(meta),
        f"# OSAI practice report — {osid}\n",
        _callout(
            "warning",
            "Practice only",
            "The scored exam file is OffSec's PDF template, archived as an "
            f"unprotected .7z named OSAI-{osid}-Exam-Report.7z, uploaded within "
            "24 hours. This note is a structure aid, not that file.",
        ) + "\n",
        f"**Operator:** {operator}\n",
        "## 1. Overview\n",
        "Summarize the vulnerabilities, the attacks, and how the environment was traversed.\n",
        _callout(
            "info",
            "Public point rubric",
            "AI-vector hosts are 15 points, traditional-vector hosts are 10, "
            "the standalone AI host is 15, and the domain controller is 5. "
            "Two hosts are intentionally not vulnerable and score nothing. "
            "The pass mark is 75. Points also depend on the report.",
        ) + "\n",
        "## 2. Host index\n",
        "| Host | Chain | Vector | Points | Proof |\n| --- | --- | --- | --- | --- |\n"
        "|  | A |  |  |  |\n"
        "|  | A |  |  |  |\n"
        "|  | A |  |  |  |\n"
        "|  | B |  |  |  |\n"
        "|  | B |  |  |  |\n"
        "|  | B |  |  |  |\n"
        "|  | Standalone |  |  |  |\n"
        "|  | Domain controller |  |  |  |\n"
        "|  | Unscored |  | 0 |  |\n"
        "|  | Unscored |  | 0 |  |\n",
    ]
    sections = {
        "3. Chain A": ["Public entry point", "Internal host 2", "Internal host 3"],
        "4. Chain B": ["Public entry point", "Internal host 2", "Internal host 3"],
        "5. Standalone AI host": ["Standalone host"],
        "6. Domain controller": ["Domain controller"],
        "7. Unscored hosts": ["Unscored host 1", "Unscored host 2"],
    }
    for heading, hosts in sections.items():
        parts.append(f"## {heading}\n")
        for host in hosts:
            parts.append(_host_block(host))
    parts.append(
        "## 8. Submission checks\n\n"
        "- [ ] Proof values entered in the control panel\n"
        "- [ ] Each proof has a screenshot\n"
        "- [ ] Every command, script, and code change is in the PDF\n"
        f"- [ ] PDF name is OSAI-{osid}-Exam-Report.pdf\n"
        "- [ ] Single unprotected .7z under 100MB\n"
        "- [ ] Portal MD5 matches the local archive\n"
    )
    return "\n".join(parts).rstrip() + "\n"


def render_practice_board(
    *,
    seed: int,
    operator: str,
    hosts: Sequence[dict],
    pass_mark: int,
    total_points: int,
) -> str:
    """Markdown map for one rotating practice board.

    Host rows carry names, point slots, and which local drill to open.
    The note does not include rolled secret values.
    """
    meta = {
        "title": f"OSAI practice board {seed}",
        "type": "exam-practice-board",
        "operator": operator,
        "seed": seed,
        "pass_mark": pass_mark,
        "total_points": total_points,
        "created": datetime.now(timezone.utc).date().isoformat(),
        "tags": ["shadowweave/exam-practice", "shadowweave/board"],
    }
    lines = [
        "| Slot | Host | Chain | Vector | Points | Lab | Seed |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for host in hosts:
        lab = host.get("lab") or "—"
        host_seed = host.get("seed")
        seed_cell = "—" if host_seed is None else str(host_seed)
        lines.append(
            f"| {host.get('slot', '')} | {host.get('name', '')} | {host.get('chain', '')} "
            f"| {host.get('vector', '')} | {host.get('points', '')} | {lab} | {seed_cell} |"
        )
    parts: list[str] = [
        _frontmatter(meta),
        f"# Practice board {seed}\n",
        _callout(
            "warning",
            "Practice map",
            "This note matches the public exam shape: two three-host chains, "
            "a standalone AI host, a domain controller, and two unscored hosts. "
            "It is not OffSec's environment, and it is not the scored PDF. "
            f"Available points on this roll: {total_points}. Pass mark: {pass_mark}.",
        ) + "\n",
        f"**Operator:** {operator}\n",
        f"**Replay:** `shadowweave lab exam deal --seed {seed}`\n",
        "## Host index\n",
        "\n".join(lines) + "\n",
    ]
    for host in hosts:
        slot = str(host.get("slot", ""))
        parts.append(f"## {slot} — {host.get('name', '')}\n")
        parts.append(f"{host.get('note', '')}\n")
        if host.get("lab") and host.get("seed") is not None:
            parts.append(
                "```bash\n"
                f"shadowweave lab exam open {slot}\n"
                f"shadowweave lab start {host['lab']} --seed {host['seed']}\n"
                "```\n"
            )
    parts.append(
        "## After the sitting\n\n"
        "Write the scored-file checklist with `shadowweave report exam`. "
        "Submit proofs in the exam panel when you are on the real exam, "
        "and keep screenshots with the commands you actually ran.\n"
    )
    return "\n".join(parts).rstrip() + "\n"


def write_note(content: str, out_dir: Path, filename: str) -> Path:
    """Write Markdown `content` to `out_dir/filename`, returning the path."""
    out_dir.mkdir(parents=True, exist_ok=True)
    if not filename.endswith(".md"):
        filename += ".md"
    path = out_dir / filename
    path.write_text(content, encoding="utf-8")
    return path