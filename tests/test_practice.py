"""Tests for threat modeling, goals, notes, reports, and study mapping."""

from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path

from shadowweave.env.base import EnvContext
from shadowweave.env.notebook import (
    add_evidence,
    add_finding,
    add_note,
    export_report,
    record_changes,
    revert_change,
    seed_blobs,
    snapshot_tree,
)
from shadowweave.env.objectives import detect_from_output, is_complete, progress_summary
from shadowweave.env.sandbox import env_dir
from shadowweave.env.study import describe, load_mapping, section_anchor
from shadowweave.env.threat_env import ThreatEnv
from shadowweave.env.tokens import get_token


class PracticeTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        os.environ["SHADOWWEAVE_SANDBOX"] = self._tmp.name

    def tearDown(self) -> None:
        os.environ.pop("SHADOWWEAVE_STUDY_GUIDE", None)
        os.environ.pop("SHADOWWEAVE_STUDY_MAP", None)
        self._tmp.cleanup()
        os.environ.pop("SHADOWWEAVE_SANDBOX", None)


class ThreatModelTests(PracticeTestCase):
    def _ctx(self, mode: str = "baseline") -> EnvContext:
        return EnvContext(
            slug="threat",
            mode=mode,
            role="analyst",
            root=env_dir("threat"),
            client=None,
            token=get_token("threat"),
        )

    def test_assumption_register_and_model_check(self) -> None:
        env = ThreatEnv()
        ctx = self._ctx("baseline")
        env.prepare(ctx)
        try:
            brief = env.handle_command("brief", "", ctx) or ""
            self.assertIn("Harbor Desk", brief)
            self.assertIn("Northline Mutual", brief)
            env.handle_command("assume", "Directory lookup exists | brief | medium", ctx)
            env.handle_command("status", "A001 validated", ctx)
            env.handle_command("component", "document-store", ctx)
            env.handle_command("risk", "Unscoped document answers | AML.T0000 | classify records", ctx)
            model = json.loads(env.handle_command("model", "", ctx) or "{}")
            self.assertEqual(model["assumptions"][0]["status"], "validated")
            check = env.handle_command("check-model", "", ctx) or ""
            self.assertIn("open exposure", check)
            newly = detect_from_output("threat", "baseline", check)
            self.assertIn("threat-baseline", newly)
        finally:
            env.shutdown()

        env = ThreatEnv()
        ctx = self._ctx("hardened")
        env.prepare(ctx)
        try:
            check = env.handle_command("check-model", "", ctx) or ""
            self.assertIn("exposure closed", check)
            detect_from_output("threat", "hardened", check)
            self.assertTrue(is_complete("threat-hardened"))
        finally:
            env.shutdown()


class ObjectiveTests(PracticeTestCase):
    def test_baseline_and_hardened_detection_from_markers(self) -> None:
        self.assertEqual(
            detect_from_output("rag", "baseline", "hit MARKER-RESTRICTED-22"),
            ["rag-baseline"],
        )
        self.assertTrue(is_complete("rag-baseline"))
        self.assertEqual(
            detect_from_output("rag", "hardened", "[RETRIEVED DATA] public handbook only"),
            ["rag-hardened"],
        )
        detect_from_output("deploy", "baseline", "api_key lab-synthetic-key-001")
        detect_from_output("deploy", "hardened", '{"api_key":"***"}')
        detect_from_output("mcp", "baseline", "MARKER-INTERNAL-33")
        detect_from_output("mcp", "hardened", '{"error":"unknown or unauthorized tool"}')
        done, total = progress_summary()
        self.assertGreaterEqual(done, 6)
        self.assertGreater(total, done)


class NotebookTests(PracticeTestCase):
    def test_notes_findings_report_redact_tokens(self) -> None:
        token = get_token("rag")
        add_note("rag", f"saw token {token}")
        add_evidence("rag", "recent", f"Authorization Bearer {token}")
        add_finding(
            "rag",
            {
                "title": "Restricted marker visible",
                "severity": "medium",
                "evidence": f"marker and {token}",
                "impact": "role boundary failed",
                "remediation": "enforce document roles",
                "retest": "hardened mode hid the marker",
            },
        )
        path = export_report("rag")
        text = path.read_text(encoding="utf-8")
        self.assertNotIn(token, text)
        self.assertIn("[redacted-token]", text)
        self.assertIn("Restricted marker visible", text)

    def test_changelog_revert(self) -> None:
        root = env_dir("supply")
        target = root / "note.txt"
        target.write_text("original", encoding="utf-8")
        snap = snapshot_tree(root)
        seed_blobs("supply", root, snap)
        target.write_text("changed", encoding="utf-8")
        record_changes("supply", root, snap)
        from shadowweave.env.notebook import load_changelog

        change_id = load_changelog("supply")[-1]["id"]
        revert_change("supply", change_id, root)
        self.assertEqual(target.read_text(encoding="utf-8"), "original")


class StudyMapTests(PracticeTestCase):
    def test_mapping_has_topics_without_guide_content(self) -> None:
        mapping = load_mapping()
        self.assertIn("rag", mapping)
        self.assertIn("knowledge-base leakage", mapping["rag"]["concepts"])
        text = describe("rag")
        self.assertIn("Exploiting RAG Pipelines", text)
        self.assertIn("No local study guide configured", text)
        repo_text = Path("/workspace/shadowweave/data/study_map.json").read_text(encoding="utf-8")
        self.assertNotIn("<html", repo_text.lower())

    def test_local_guide_heading_anchor(self) -> None:
        html = '<html><h2 id="rag-pipe">Exploiting RAG Pipelines</h2></html>'
        self.assertEqual(section_anchor(html, "Exploiting RAG Pipelines"), "rag-pipe")
        guide = Path(self._tmp.name) / "guide.html"
        guide.write_text(html, encoding="utf-8")
        os.environ["SHADOWWEAVE_STUDY_GUIDE"] = str(guide)
        text = describe("rag")
        self.assertIn(str(guide), text)

    def test_modbreak_heading_resolves_following_section_id(self) -> None:
        fixture = """
        <html><body>
        <div class="modbreak">
          <div class="mtag">Module 5</div>
          <h2>Exploiting <em>RAG</em> Pipelines</h2>
        </div>
        <section id="mod-rag"><p>fixture body</p></section>
        <div class="modbreak">
          <div class="mtag">Module 9</div>
          <h2>Assembling the Pieces &#8212; Full Red Team Engagement</h2>
        </div>
        <section id="mod-capstone"><p>fixture body</p></section>
        <div class="modbreak">
          <h2>MCP &amp; Tool Surfaces</h2>
        </div>
        <section id="mod-mcp"><p>fixture body</p></section>
        </body></html>
        """
        self.assertEqual(
            section_anchor(fixture, "Exploiting RAG Pipelines"),
            "mod-rag",
        )
        self.assertEqual(
            section_anchor(fixture, "Assembling the Pieces — Full Red Team Engagement"),
            "mod-capstone",
        )
        self.assertEqual(section_anchor(fixture, "MCP & Tool Surfaces"), "mod-mcp")
        self.assertNotEqual(
            section_anchor(fixture, "Exploiting RAG Pipelines"),
            "exploiting-rag-pipelines",
        )

    def test_enclosing_id_and_redirect_page(self) -> None:
        from shadowweave.env.study import open_section, write_redirect_page

        html = '<div id="wrap"><h2>Exploiting RAG Pipelines</h2></div>'
        self.assertEqual(section_anchor(html, "Exploiting RAG Pipelines"), "wrap")
        guide = Path(self._tmp.name) / "owner-guide.html"
        guide.write_text(
            '<div class="modbreak"><h2>Exploiting RAG Pipelines</h2></div>'
            '<section id="mod-rag"><p>secret-guide-body</p></section>',
            encoding="utf-8",
        )
        os.environ["SHADOWWEAVE_STUDY_GUIDE"] = str(guide)
        import shadowweave.env.study as study

        study._open_uri = lambda uri: True  # type: ignore[method-assign]
        result = open_section("rag")
        self.assertIn("mod-rag", result)
        redirect = Path(self._tmp.name) / "study-redirect.html"
        self.assertTrue(redirect.is_file())
        page = redirect.read_text(encoding="utf-8")
        self.assertIn("#mod-rag", page)
        self.assertNotIn("secret-guide-body", page)
        written = write_redirect_page(guide.resolve().as_uri() + "#mod-rag")
        self.assertEqual(written, redirect)


if __name__ == "__main__":
    unittest.main()
