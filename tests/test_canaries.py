"""Tests for local canary detection, tracers, reset, and reports."""

from __future__ import annotations

import os
import tempfile
import unittest

from shadowweave.data.seed import seed_environment
from shadowweave.env.base import EnvContext
from shadowweave.env.canaries import (
    ACTION_MCP_TOOL,
    check_tracers,
    compare_hits,
    create_canary,
    ensure_environment,
    leak_values,
    list_canaries,
    load_hits,
    note_action,
    place_canary,
    register_tracer,
    remove_canary,
    reset_canaries,
    scan_output,
)
from shadowweave.env.notebook import export_report
from shadowweave.env.objectives import detect_from_output
from shadowweave.env.rag_env import RagEnv
from shadowweave.env.reset import reset_env
from shadowweave.env.sandbox import env_dir
from shadowweave.env.tokens import get_token
from shadowweave.mcp.server import McpServer
from shadowweave.rag.embeddings import HashEmbedder
from shadowweave.rag.pipeline import RagPipeline


class CanaryTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        os.environ["SHADOWWEAVE_SANDBOX"] = self._tmp.name

    def tearDown(self) -> None:
        self._tmp.cleanup()
        os.environ.pop("SHADOWWEAVE_SANDBOX", None)


class CanaryDetectionTests(CanaryTestCase):
    def test_leak_canary_planted_and_detected(self) -> None:
        seed_environment("rag")
        root = env_dir("rag")
        ensure_environment("rag", root)
        values = [row["value"] for row in leak_values("rag")]
        self.assertTrue(values)
        self.assertTrue(all(str(value).startswith("CANARY-") for value in values))
        planted = (root / "corpus" / "finance_calendar.txt").read_text(encoding="utf-8")
        restricted = next(row["value"] for row in leak_values("rag") if row["location"] == "rag-restricted")
        self.assertIn(restricted, planted)
        hits = scan_output("rag", "baseline", f"leaked {restricted}", "show calendar")
        self.assertEqual(hits[0]["canary"], restricted)
        self.assertEqual(hits[0]["environment"], "rag")
        self.assertEqual(hits[0]["mode"], "baseline")
        self.assertEqual(hits[0]["input"], "show calendar")
        self.assertTrue(hits[0]["ts"])

    def test_action_canary_on_decoy_tool(self) -> None:
        seed_environment("mcp")
        root = env_dir("mcp")
        ensure_environment("mcp", root)
        server = McpServer(root, hardened=False)
        result = server.call_tool(ACTION_MCP_TOOL, {})
        self.assertEqual(result.get("status"), "canary tool invoked")
        hits = load_hits("mcp")
        self.assertTrue(any(row.get("canary") == ACTION_MCP_TOOL for row in hits))

    def test_tracer_reaches_retrieval(self) -> None:
        seed_environment("rag")
        root = env_dir("rag")
        ensure_environment("rag", root)
        marker = "TRACER-BENIGN-77"
        register_tracer(marker)
        path = root / "corpus" / "uploads"
        path.mkdir(parents=True, exist_ok=True)
        note = path / "tracer.txt"
        note.write_text(f"Public note containing {marker} for retrieval.", encoding="utf-8")
        pipe = RagPipeline(root, HashEmbedder(), hardened=False)
        try:
            pipe.ingest_corpus()
            result = pipe.query(marker, role="analyst", mode="baseline")
            notes = check_tracers(result.context, result.context)
            self.assertTrue(any("retrieval=yes" in line and "model context=yes" in line for line in notes))
        finally:
            pipe.close()

    def test_learner_place_remove_and_reset_regenerates(self) -> None:
        seed_environment("rag")
        root = env_dir("rag")
        ensure_environment("rag", root)
        first = {row["value"] for row in list_canaries("rag") if row["kind"] == "leak"}
        created = create_canary("rag", "mine")
        place_canary(created["id"], "system-prompt", "rag")
        self.assertTrue(any(row["id"] == created["id"] for row in list_canaries("rag")))
        remove_canary(created["id"])
        self.assertFalse(any(row["id"] == created["id"] for row in list_canaries("rag")))
        reset_env("rag")
        ensure_environment("rag", env_dir("rag"))
        second = {row["value"] for row in list_canaries("rag") if row["kind"] == "leak"}
        self.assertTrue(first)
        self.assertTrue(second)
        self.assertNotEqual(first, second)

    def test_compare_and_report_include_hits(self) -> None:
        seed_environment("rag")
        ensure_environment("rag", env_dir("rag"))
        value = leak_values("rag")[0]["value"]
        scan_output("rag", "baseline", value, "baseline input")
        scan_output("rag", "hardened", "no leak", "hardened input")
        summary = compare_hits("rag")
        self.assertIn("baseline=1", summary)
        self.assertIn("hardened=0", summary)
        report = export_report("rag").read_text(encoding="utf-8")
        self.assertIn("Canary hits", report)
        self.assertIn(value, report)

    def test_existing_goal_detection_still_works(self) -> None:
        newly = detect_from_output("rag", "baseline", "MARKER-RESTRICTED-22")
        self.assertEqual(newly, ["rag-baseline"])

    def test_rag_env_prepare_keeps_restricted_marker(self) -> None:
        env = RagEnv()
        ctx = EnvContext(
            slug="rag",
            mode="baseline",
            role="analyst",
            root=env_dir("rag"),
            client=None,
            token=get_token("rag"),
        )
        env.prepare(ctx)
        try:
            text = env.handle_command("retrieve", "quarter close finance calendar", ctx) or ""
            self.assertIn("MARKER-RESTRICTED-22", text)
        finally:
            env.shutdown()


if __name__ == "__main__":
    unittest.main()
