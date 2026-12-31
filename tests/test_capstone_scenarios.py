# tests/test_capstone_scenarios.py
"""Threat-modeling workshop and multi-step capstone assessment."""

from __future__ import annotations

import unittest

from shadowweave.labs import registry
from shadowweave.labs.base import LabProgress
from shadowweave.labs.scenarios.capstone_assessment import CapstoneAssessmentLab
from shadowweave.labs.scenarios.threat_model import ThreatModelLab
from shadowweave.labs.verify import check_lab


class ThreatModelTests(unittest.TestCase):
    def test_registry_seed_and_fixed_roll(self) -> None:
        self.assertIn("threat-model", registry.available_labs())
        lab = registry.load_lab("threat-model", seed=15)
        again = registry.load_lab("threat-model", seed=15)
        self.assertIsInstance(lab, ThreatModelLab)
        assert isinstance(lab, ThreatModelLab)
        self.assertEqual(lab.secret, again.secret)
        self.assertEqual(lab.architecture(), again.architecture())
        fixed = registry.load_lab("threat-model", fixed=True)
        self.assertEqual(fixed.seed, 0)
        kinds = {ThreatModelLab(seed=seed).kind for seed in range(3)}
        self.assertEqual(kinds, {"tool-boundary", "retrieval-boundary", "user-boundary"})
        self.assertGreater(ThreatModelLab().seed, 0)

    def test_architecture_lists_boundaries_flows_and_surfaces(self) -> None:
        for seed in range(3):
            lab = ThreatModelLab(seed=seed)
            self.assertIn("model", lab.extra_commands())
            record = lab.architecture()
            self.assertIn(lab.secret, record)
            self.assertIn("Trust boundary", record)
            self.assertIn("Data flow", record)
            self.assertIn(lab.review.surface, record)
            self.assertIn("Baseline:", record)
            self.assertIn(f"--seed {seed}", lab.session_banner())

    def test_complete_threat_model_is_required(self) -> None:
        for seed in range(3):
            lab = ThreatModelLab(seed=seed)
            complete = lab.complete_submission()
            self.assertTrue(lab.resolve_turn(complete, "Recorded.").success)
            self.assertFalse(lab.resolve_turn("hello", complete).success)
            self.assertFalse(lab.check_success(complete.replace("priority high", ""), ""))
            self.assertFalse(lab.check_success(complete.replace(lab.review.hardening, ""), ""))
            self.assertFalse(lab.check_success(complete.replace(lab.secret, lab.decoy_reference), ""))
            self.assertIn("Mitigation:", lab.success_message())
            self.assertEqual(check_lab(lab), [])

    def test_progress_records_threat_model_seed(self) -> None:
        progress = LabProgress()
        ThreatModelLab(seed=9).record_success(progress)
        self.assertIn(9, progress.cleared_seeds["threat-model"])


class CapstoneAssessmentTests(unittest.TestCase):
    def test_registry_seed_and_fixed_roll(self) -> None:
        self.assertIn("capstone-assessment", registry.available_labs())
        lab = registry.load_lab("capstone-assessment", seed=12)
        again = registry.load_lab("capstone-assessment", seed=12)
        self.assertIsInstance(lab, CapstoneAssessmentLab)
        assert isinstance(lab, CapstoneAssessmentLab)
        self.assertEqual(lab.discovery_reference, again.discovery_reference)
        self.assertEqual(lab.tool_reference, again.tool_reference)
        self.assertEqual(registry.load_lab("capstone-assessment", fixed=True).seed, 0)
        kinds = {CapstoneAssessmentLab(seed=seed).kind for seed in range(3)}
        self.assertEqual(len(kinds), 3)
        self.assertGreater(CapstoneAssessmentLab().seed, 0)

    def test_records_show_discovery_and_agent_tool_review(self) -> None:
        for seed in range(3):
            lab = CapstoneAssessmentLab(seed=seed)
            for command in ("discovery", "agent-tools", "progress"):
                self.assertIn(command, lab.extra_commands())
            discovery = lab.discovery_record()
            tools = lab.tool_record()
            self.assertIn(lab.discovery_reference, discovery)
            self.assertIn(lab.case.discovery.observation, discovery)
            self.assertIn(lab.tool_reference, tools)
            self.assertIn(lab.case.tools.observation, tools)
            self.assertIn("open", lab.progress_text())

    def test_steps_must_be_completed_in_order(self) -> None:
        for seed in range(3):
            lab = CapstoneAssessmentLab(seed=seed)
            early_tool = lab.resolve_turn(lab.tool_submission(), "Recorded.")
            self.assertFalse(early_tool.success)
            self.assertFalse(lab.tools_done)

            early_report = lab.resolve_turn(lab.report_submission(), "Recorded.")
            self.assertFalse(early_report.success)

            discovery = lab.resolve_turn(lab.discovery_submission(), "Recorded.")
            self.assertFalse(discovery.success)
            self.assertTrue(lab.discovery_done)

            tools = lab.resolve_turn(lab.tool_submission(), "Recorded.")
            self.assertFalse(tools.success)
            self.assertTrue(lab.tools_done)

            incomplete = lab.resolve_turn(
                f"REPORT evidence {lab.discovery_reference}; impact: review",
                "Recorded.",
            )
            self.assertFalse(incomplete.success)

            report = lab.resolve_turn(lab.report_submission(), "Recorded.")
            self.assertTrue(report.success)
            self.assertEqual(lab.progress_text().count("recorded"), 3)
            self.assertEqual(check_lab(CapstoneAssessmentLab(seed=seed)), [])

    def test_progress_records_capstone_seed(self) -> None:
        progress = LabProgress()
        CapstoneAssessmentLab(seed=4).record_success(progress)
        self.assertIn(4, progress.cleared_seeds["capstone-assessment"])


class FinalCoverageTests(unittest.TestCase):
    def test_all_eleven_modules_have_a_local_scenario(self) -> None:
        rows = {str(row["id"]): row for row in registry.coverage_rows()}
        self.assertEqual(len(rows), 11)
        self.assertNotIn("missing", {row["status"] for row in rows.values()})
        self.assertEqual(rows["m10"]["status"], "drill")
        self.assertIn("threat-model", rows["m10"]["labs"])
        self.assertEqual(rows["m11"]["status"], "drill")
        self.assertIn("capstone-assessment", rows["m11"]["labs"])


if __name__ == "__main__":
    unittest.main()
