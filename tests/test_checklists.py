"""Tests for methodology checklists, environment tags, and finding scores."""

from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path

from shadowweave.core import checklists as cl
from shadowweave.core.methodology.env_tags import ENV_TAGS, tags_for
from shadowweave.env.notebook import add_finding, export_report, parse_finding_arg


class ChecklistTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        os.environ["SHADOWWEAVE_HOME"] = self.tmp.name

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_2025_slug_and_keys_are_unchanged(self) -> None:
        checklist = cl.load_builtin("owasp-llm-top10")
        self.assertEqual(checklist.slug, "owasp-llm-top10")
        self.assertEqual(checklist.find("llm01").title, "Prompt Injection")
        self.assertEqual(checklist.find("llm08").title, "Vector and Embedding Weaknesses")
        self.assertIn("owasp-llm-top10", cl.available_checklists())

    def test_new_slugs_use_verified_ids(self) -> None:
        expected = {
            "owasp-llm-top10-2026": ["llm01", "llm10"],
            "owasp-agentic-top10-2026": ["asi01", "asi10"],
            "owasp-mcp-top10": ["mcp01", "mcp10"],
            "mitre-atlas-2026-12": ["aml-t0051", "aml-m0028"],
            "owasp-ai-testing-guide-v1": ["aitg-app-01", "aitg-dat-02"],
        }
        for slug, keys in expected.items():
            checklist = cl.load_builtin(slug)
            self.assertEqual(checklist.slug, slug)
            for key in keys:
                self.assertIsNotNone(checklist.find(key), key)
        atlas = cl.load_builtin("mitre-atlas-2026-12")
        self.assertEqual(atlas.find("aml-t0051").title, "AML.T0051 LLM Prompt Injection")
        self.assertEqual(atlas.find("aml-ta0007").title, "AML.TA0007 Stealth")
        aitg = cl.load_builtin("owasp-ai-testing-guide-v1")
        self.assertIsNone(aitg.find("aitg-app-11"))

    def test_saved_2025_state_still_loads(self) -> None:
        path = Path(self.tmp.name) / "state.json"
        checklist = cl.load_builtin("owasp-llm-top10")
        checklist.toggle("llm01")
        cl.save_state(checklist, path)
        loaded = cl.load_state(path)
        self.assertEqual(loaded.slug, "owasp-llm-top10")
        self.assertTrue(loaded.find("llm01").done)

    def test_environment_tags_are_known_ids(self) -> None:
        known_prefixes = ("LLM", "ASI", "MCP", "AML.", "AITG-")
        for slug, tags in ENV_TAGS.items():
            self.assertTrue(tags, slug)
            for tag in tags:
                self.assertTrue(tag.startswith(known_prefixes), tag)
        self.assertIn("AML.T0070", tags_for("rag"))
        self.assertIn("MCP03:2025", tags_for("mcp"))

    def test_finding_stores_tags_and_operator_scores(self) -> None:
        payload = parse_finding_arg(
            "Leak|high|marker seen|restricted text returned|filter output|retest|"
            "LLM02:2026,AML.T0024|CVSS:4.0/AV:N|6.9|AIVSS-EXAMPLE|5.5"
        )
        row = add_finding("rag", payload)
        self.assertEqual(row["tags"], ["LLM02:2026", "AML.T0024"])
        self.assertEqual(row["cvss_score"], "6.9")
        self.assertEqual(row["aivss_score"], "5.5")
        report = export_report("rag", Path(self.tmp.name) / "reports")
        text = report.read_text(encoding="utf-8")
        self.assertIn("AML.T0070", text)
        self.assertIn("LLM02:2026", text)
        self.assertIn("6.9", text)
        self.assertIn("5.5", text)


if __name__ == "__main__":
    unittest.main()
