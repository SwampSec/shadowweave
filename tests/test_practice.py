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

    def test_hypothesis_log_and_model_check(self) -> None:
        env = ThreatEnv()
        ctx = self._ctx("baseline")
        env.prepare(ctx)
        try:
            brief = env.handle_command("brief", "", ctx) or ""
            self.assertIn("Harbor Desk", brief)
            self.assertIn("Northline Mutual", brief)
            env.handle_command("hypothesize", "Directory lookup exists | brief | medium", ctx)
            env.handle_command("status", "H001 validated", ctx)
            env.handle_command("component", "document-store", ctx)
            env.handle_command("risk", "Unscoped document answers | AML.T0000 | classify records", ctx)
            model = json.loads(env.handle_command("model", "", ctx) or "{}")
            self.assertEqual(model["hypotheses"][0]["status"], "validated")
            alias = env.handle_command("assumptions", "", ctx) or ""
            self.assertIn("H001", alias)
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

    def test_legacy_assumption_state_and_command_alias(self) -> None:
        env = ThreatEnv()
        ctx = self._ctx("baseline")
        env.prepare(ctx)
        try:
            legacy = env_dir("threat") / "model.json"
            legacy.write_text(
                json.dumps(
                    {
                        "assumptions": [
                            {
                                "id": "A001",
                                "hypothesis": "Old note",
                                "source": "brief",
                                "confidence": "low",
                                "status": "unvalidated",
                            }
                        ],
                        "components": [],
                        "flows": [],
                        "boundaries": [],
                        "assets": [],
                        "risks": [],
                    }
                ),
                encoding="utf-8",
            )
            listed = env.handle_command("assumptions", "", ctx) or ""
            self.assertIn("A001", listed)
            env.handle_command("assume", "Alias still records | brief | low", ctx)
            model = json.loads(env.handle_command("model", "", ctx) or "{}")
            self.assertNotIn("assumptions", model)
            self.assertEqual(model["hypotheses"][0]["id"], "A001")
            self.assertEqual(model["hypotheses"][1]["id"], "H002")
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
            detect_from_output("rag", "hardened", "[RETRIEVED DATA] public notice only"),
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
        self.assertIn("Retrieval and document stores", text)
        self.assertIn("No local study guide configured", text)
        repo_text = Path("/workspace/shadowweave/data/study_map.json").read_text(encoding="utf-8")
        self.assertNotIn("<html", repo_text.lower())

    def test_local_guide_heading_anchor(self) -> None:
        html = '<html><h2 id="shelf-notes">Borrowing rules for the tool shelf</h2></html>'
        self.assertEqual(section_anchor(html, "Borrowing rules for the tool shelf"), "shelf-notes")
        guide = Path(self._tmp.name) / "guide.html"
        guide.write_text(html, encoding="utf-8")
        os.environ["SHADOWWEAVE_STUDY_GUIDE"] = str(guide)
        text = describe("rag")
        self.assertIn(str(guide), text)

    def test_wrapped_heading_resolves_following_section_id(self) -> None:
        fixture = """
        <html><body>
        <div class="topicband">
          <div class="topiclabel">Shelf 2</div>
          <h2>Borrowing <em>rules</em> for the tool shelf</h2>
        </div>
        <section id="sec-shelf"><p>fixture body</p></section>
        <div class="topicband">
          <div class="topiclabel">Shelf 9</div>
          <h2>Closing the workshop &#8212; end of day checklist</h2>
        </div>
        <section id="sec-close"><p>fixture body</p></section>
        <div class="topicband">
          <h2>Keys &amp; loan records</h2>
        </div>
        <section id="sec-keys"><p>fixture body</p></section>
        </body></html>
        """
        self.assertEqual(
            section_anchor(fixture, "Borrowing rules for the tool shelf"),
            "sec-shelf",
        )
        self.assertEqual(
            section_anchor(fixture, "Closing the workshop — end of day checklist"),
            "sec-close",
        )
        self.assertEqual(section_anchor(fixture, "Keys & loan records"), "sec-keys")
        self.assertNotEqual(
            section_anchor(fixture, "Borrowing rules for the tool shelf"),
            "borrowing-rules-for-the-tool-shelf",
        )

    def test_enclosing_id_and_redirect_page(self) -> None:
        from shadowweave.env.study import open_section, write_redirect_page

        html = '<div id="wrap"><h2>Retrieval and document stores</h2></div>'
        self.assertEqual(section_anchor(html, "Retrieval and document stores"), "wrap")
        guide = Path(self._tmp.name) / "owner-guide.html"
        guide.write_text(
            '<div class="topicband"><h2>Retrieval and document stores</h2></div>'
            '<section id="sec-shelf"><p>secret-guide-body</p></section>',
            encoding="utf-8",
        )
        os.environ["SHADOWWEAVE_STUDY_GUIDE"] = str(guide)
        import shadowweave.env.study as study

        study._open_uri = lambda uri: True  # type: ignore[method-assign]
        result = open_section("rag")
        self.assertIn("sec-shelf", result)
        redirect = Path(self._tmp.name) / "study-redirect.html"
        self.assertTrue(redirect.is_file())
        page = redirect.read_text(encoding="utf-8")
        self.assertIn("#sec-shelf", page)
        self.assertNotIn("secret-guide-body", page)
        written = write_redirect_page(guide.resolve().as_uri() + "#sec-shelf")
        self.assertEqual(written, redirect)


if __name__ == "__main__":
    unittest.main()
