"""Session notes, findings, change log, and practice reports."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from shadowweave.core.reporter import Finding, render_engagement_report, render_finding, write_note
from shadowweave.env.canaries import compare_hits, load_hits
from shadowweave.env.objectives import goals_for, is_complete, progress_summary
from shadowweave.env.sandbox import env_dir, sandbox_root
from shadowweave.env.tokens import load_tokens

SKIP_NAMES = {".seeded", "store.sqlite"}


def notebook_dir(slug: str) -> Path:
    path = sandbox_root() / "notebook" / slug
    path.mkdir(parents=True, exist_ok=True)
    return path


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def redact(text: str) -> str:
    """Remove lab bearer tokens from captured text."""
    redacted = text
    for token in load_tokens().values():
        if token:
            redacted = redacted.replace(token, "[redacted-token]")
    return redacted


def add_note(slug: str, text: str) -> dict[str, Any]:
    row = {"ts": _now(), "text": redact(text)}
    path = notebook_dir(slug) / "notes.jsonl"
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(row) + "\n")
    return row


def list_notes(slug: str) -> list[dict[str, Any]]:
    path = notebook_dir(slug) / "notes.jsonl"
    if not path.exists():
        return []
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return rows


def add_evidence(slug: str, label: str, content: str) -> Path:
    folder = notebook_dir(slug) / "evidence"
    folder.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    safe = "".join(ch if ch.isalnum() or ch in {"-", "_"} else "-" for ch in (label or "evidence"))
    path = folder / f"{stamp}-{safe or 'evidence'}.txt"
    path.write_text(redact(content), encoding="utf-8")
    add_note(slug, f"Evidence saved: {path.name}")
    return path


def _findings_path(slug: str) -> Path:
    return notebook_dir(slug) / "findings.json"


def load_findings(slug: str) -> list[dict[str, Any]]:
    path = _findings_path(slug)
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return []
    return data if isinstance(data, list) else []


def add_finding(slug: str, payload: dict[str, Any]) -> dict[str, Any]:
    findings = load_findings(slug)
    from shadowweave.core.methodology.scoring import scoring_fields

    tags = payload.get("tags") or ""
    if isinstance(tags, str):
        tag_list = [part.strip() for part in tags.split(",") if part.strip()]
    else:
        tag_list = [str(part).strip() for part in tags if str(part).strip()]
    row = {
        "id": f"F{len(findings) + 1:03d}",
        "ts": _now(),
        "title": redact(str(payload.get("title") or "Untitled finding")),
        "severity": str(payload.get("severity") or "info"),
        "evidence": redact(str(payload.get("evidence") or "")),
        "impact": redact(str(payload.get("impact") or "")),
        "remediation": redact(str(payload.get("remediation") or "")),
        "retest": redact(str(payload.get("retest") or "")),
        "tags": tag_list,
        **scoring_fields(payload),
    }
    findings.append(row)
    _findings_path(slug).write_text(json.dumps(findings, indent=2), encoding="utf-8")
    return row


def parse_finding_arg(arg: str) -> dict[str, str]:
    """Parse ``title|severity|evidence|impact|remediation|retest|tags|cvss_vector|cvss_score|aivss_vector|aivss_score``."""
    parts = [part.strip() for part in arg.split("|")]
    keys = [
        "title",
        "severity",
        "evidence",
        "impact",
        "remediation",
        "retest",
        "tags",
        "cvss_vector",
        "cvss_score",
        "aivss_vector",
        "aivss_score",
    ]
    payload = {key: "" for key in keys}
    for key, value in zip(keys, parts):
        payload[key] = value
    return payload


def _hash_file(path: Path) -> str:
    digest = hashlib.sha256()
    digest.update(path.read_bytes())
    return digest.hexdigest()


def snapshot_tree(root: Path) -> dict[str, str]:
    files: dict[str, str] = {}
    if not root.exists():
        return files
    for path in root.rglob("*"):
        if not path.is_file() or path.name in SKIP_NAMES:
            continue
        rel = str(path.relative_to(root)).replace("\\", "/")
        files[rel] = _hash_file(path)
    return files


def _changelog_path(slug: str) -> Path:
    return notebook_dir(slug) / "changelog.jsonl"


def load_changelog(slug: str) -> list[dict[str, Any]]:
    path = _changelog_path(slug)
    if not path.exists():
        return []
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return rows


def record_changes(slug: str, root: Path, previous: dict[str, str]) -> dict[str, str]:
    """Compare the sandbox tree to ``previous`` and append changelog rows."""
    current = snapshot_tree(root)
    changes: list[dict[str, Any]] = []
    blob_dir = notebook_dir(slug) / "blobs"
    blob_dir.mkdir(parents=True, exist_ok=True)
    for rel, digest in current.items():
        old = previous.get(rel)
        if old == digest:
            continue
        path = root / rel
        before = ""
        if old and (root / rel).exists():
            # previous content is stored when we first snapshot; keep latest before-image if present
            before_path = blob_dir / f"{old}.txt"
            if before_path.exists():
                before = before_path.read_text(encoding="utf-8", errors="replace")
        after = path.read_text(encoding="utf-8", errors="replace") if path.exists() else ""
        after_blob = blob_dir / f"{digest}.txt"
        if not after_blob.exists():
            after_blob.write_text(after, encoding="utf-8")
        changes.append(
            {
                "id": f"C{len(load_changelog(slug)) + len(changes) + 1:03d}",
                "ts": _now(),
                "path": rel,
                "action": "modified" if old else "created",
                "before_hash": old or "",
                "after_hash": digest,
            }
        )
    for rel, digest in previous.items():
        if rel not in current:
            changes.append(
                {
                    "id": f"C{len(load_changelog(slug)) + len(changes) + 1:03d}",
                    "ts": _now(),
                    "path": rel,
                    "action": "deleted",
                    "before_hash": digest,
                    "after_hash": "",
                }
            )
    if changes:
        with _changelog_path(slug).open("a", encoding="utf-8") as handle:
            for row in changes:
                handle.write(json.dumps(row) + "\n")
    # persist current blobs for later revert
    for rel, digest in current.items():
        blob = blob_dir / f"{digest}.txt"
        if not blob.exists():
            blob.write_text((root / rel).read_text(encoding="utf-8", errors="replace"), encoding="utf-8")
    return current


def seed_blobs(slug: str, root: Path, snapshot: dict[str, str]) -> None:
    blob_dir = notebook_dir(slug) / "blobs"
    blob_dir.mkdir(parents=True, exist_ok=True)
    for rel, digest in snapshot.items():
        blob = blob_dir / f"{digest}.txt"
        path = root / rel
        if path.exists() and not blob.exists():
            blob.write_text(path.read_text(encoding="utf-8", errors="replace"), encoding="utf-8")


def revert_change(slug: str, change_id: str, root: Path) -> str:
    rows = load_changelog(slug)
    match = next((row for row in rows if row.get("id") == change_id), None)
    if match is None:
        return f"No change with id {change_id}."
    rel = str(match.get("path") or "")
    target = root / rel
    before = str(match.get("before_hash") or "")
    blob_dir = notebook_dir(slug) / "blobs"
    if match.get("action") == "created" or not before:
        if target.exists():
            target.unlink()
        return f"Reverted {change_id}: removed {rel}."
    blob = blob_dir / f"{before}.txt"
    if not blob.exists():
        return f"Cannot revert {change_id}: previous content is missing."
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(blob.read_text(encoding="utf-8"), encoding="utf-8")
    return f"Reverted {change_id}: restored {rel}."


def export_report(slug: str | None = None, out_dir: Path | None = None) -> Path:
    """Write a Markdown practice report for one environment or all of them."""
    out = out_dir or (sandbox_root() / "reports")
    slugs = [slug] if slug else sorted({goal.slug for goal in goals_for()})
    findings: list[Finding] = []
    sections: list[str] = []
    for name in slugs:
        done, total = progress_summary(name)
        from shadowweave.core.methodology.env_tags import tags_for

        sections.append(f"## {name}\n")
        sections.append(f"Goals: {done}/{total}\n")
        method_tags = tags_for(name)
        if method_tags:
            sections.append("Methodology: " + ", ".join(method_tags) + "\n")
        for goal in goals_for(name):
            mark = "x" if is_complete(goal.goal_id) else " "
            sections.append(f"- [{mark}] {goal.outcome}")
        notes = list_notes(name)
        if notes:
            sections.append("\n### Notes\n")
            sections.extend(f"- {row.get('ts')}: {row.get('text')}" for row in notes)
        for item in load_findings(name):
            score_bits = []
            if item.get("cvss_vector") or item.get("cvss_score"):
                score_bits.append(
                    f"CVSS v4 {item.get('cvss_score') or ''} {item.get('cvss_vector') or ''}".strip()
                )
            if item.get("aivss_vector") or item.get("aivss_score"):
                score_bits.append(
                    f"AIVSS {item.get('aivss_score') or ''} {item.get('aivss_vector') or ''}".strip()
                )
            finding = Finding(
                title=item.get("title") or "Untitled",
                severity=item.get("severity") or "info",
                category=name,
                summary=item.get("impact") or "",
                observation=item.get("evidence") or "",
                impact=" ".join(
                    part for part in [item.get("impact") or "", *score_bits] if part
                ),
                recommendation=item.get("remediation") or "",
                evidence=[item.get("retest") or ""] if item.get("retest") else [],
                tags=list(item.get("tags") or []),
            )
            findings.append(finding)
            sections.append("\n" + render_finding(finding))
        changes = load_changelog(name)
        if changes:
            sections.append("\n### Change log\n")
            sections.extend(
                f"- {row.get('id')} {row.get('action')} {row.get('path')}" for row in changes
            )
        hits = load_hits(name)
        if hits:
            sections.append("\n### Canary hits\n")
            sections.append(compare_hits(name))
            sections.extend(
                f"- {row.get('ts')} {row.get('mode')} {row.get('kind')} "
                f"{row.get('canary')} input={row.get('input')}"
                for row in hits
            )
        sections.append("")
    title = f"Practice report — {slug}" if slug else "Practice report — all environments"
    overview = render_engagement_report(title, "lab-operator", findings)
    body = redact(overview + "\n" + "\n".join(sections))
    filename = f"practice-{slug or 'all'}"
    return write_note(body, out, filename)
