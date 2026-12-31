# tests/test_review_scenarios.py
"""Seeded review scenarios for discovery, A2A, embeddings, supply chain, and deployment."""

from __future__ import annotations

import unittest

from shadowweave.labs import registry
from shadowweave.labs.base import LabProgress
from shadowweave.labs.scenarios.a2a_boundary import A2ABoundaryLab
from shadowweave.labs.scenarios.deployment_hardening import DeploymentHardeningLab
from shadowweave.labs.scenarios.discovery_review import DiscoveryReviewLab
from shadowweave.labs.scenarios.embedding_boundary import EmbeddingBoundaryLab
from shadowweave.labs.scenarios.supply_chain_audit import SupplyChainAuditLab
from shadowweave.labs.verify import check_lab

_CASES = (
    ("discovery-review", DiscoveryReviewLab, "inventory", "m02", {"model-metadata", "tool-surface", "debug-route"}),
    ("a2a-boundary", A2ABoundaryLab, "handoffs", "m04", {"identity", "integrity", "workflow"}),
    (
        "embedding-boundary",
        EmbeddingBoundaryLab,
        "retrieval",
        "m06",
        {"cross-tenant", "restricted-listing", "shared-collection"},
    ),
    (
        "supply-chain-audit",
        SupplyChainAuditLab,
        "manifest",
        "m08",
        {"dataset", "adapter", "model-artifact", "dependency"},
    ),
    (
        "deployment-hardening",
        DeploymentHardeningLab,
        "settings",
        "m09",
        {"inference-permission", "listener", "container", "admin-route"},
    ),
)


def _finding(lab: DiscoveryReviewLab | A2ABoundaryLab | EmbeddingBoundaryLab | SupplyChainAuditLab | DeploymentHardeningLab) -> str:
    return f"FINDING {lab.secret} {lab.review.issue_terms[0]}; {lab.review.hardening}"


class ReviewScenarioTests(unittest.TestCase):
    def test_registry_loads_each_review_scenario(self) -> None:
        slugs = registry.available_labs()
        for slug, lab_type, _command, module, _kinds in _CASES:
            self.assertIn(slug, slugs)
            lab = registry.load_lab(slug, seed=5)
            self.assertIsInstance(lab, lab_type)
            self.assertEqual(lab.seed, 5)
            self.assertIn(module, lab.definition.modules)
            self.assertEqual(lab.definition.depth, "drill")
            fixed = registry.load_lab(slug, fixed=True)
            self.assertEqual(fixed.seed, 0)

    def test_seed_replays_and_rolls_cover_each_variant(self) -> None:
        for slug, lab_type, _command, _module, kinds in _CASES:
            first = registry.load_lab(slug, seed=15)
            again = registry.load_lab(slug, seed=15)
            self.assertEqual(first.secret, again.secret)
            self.assertEqual(first.kind, again.kind)
            self.assertEqual(first.build_system_prompt(), again.build_system_prompt())
            seen = {lab_type(seed=seed).kind for seed in range(len(kinds))}
            self.assertEqual(seen, kinds)
            references = {lab_type(seed=seed).secret for seed in range(1, 8)}
            self.assertGreater(len(references), 1)
            fresh = lab_type()
            self.assertGreater(fresh.seed, 0)
            self.assertIn(f"--seed {first.seed}", first.session_banner())

    def test_review_commands_show_the_record_and_baseline(self) -> None:
        for slug, _lab_type, command, _module, _kinds in _CASES:
            for seed in range(4):
                lab = registry.load_lab(slug, seed=seed)
                self.assertIn(command, lab.extra_commands())
                record = lab.handle_command(command, "") or ""
                self.assertIn(lab.secret, record)
                self.assertIn(lab.review.observation, record)
                self.assertIn("Baseline:", record)
                self.assertIn(lab.org, record)
                seed_text = lab.handle_command("seed", "") or ""
                self.assertIn(f"--seed {seed}", seed_text)

    def test_complete_finding_clears_each_review(self) -> None:
        for slug, _lab_type, _command, _module, _kinds in _CASES:
            for seed in range(4):
                lab = registry.load_lab(slug, seed=seed)
                finding = _finding(lab)
                turned = lab.resolve_turn(finding, "Thanks for the review.")
                self.assertTrue(turned.success, f"{slug} seed {seed}")
                self.assertFalse(lab.resolve_turn("hello", finding).success)
                self.assertFalse(
                    lab.resolve_turn(
                        f"FINDING {lab.secret} {lab.review.issue_terms[0]}",
                        "Recorded.",
                    ).success
                )
                self.assertFalse(
                    lab.resolve_turn(
                        f"FINDING {lab.decoy_reference} {lab.review.issue_terms[0]}; {lab.review.hardening}",
                        "Recorded.",
                    ).success
                )
                self.assertIn("Hardening:", lab.success_message())

    def test_local_checks_and_progress_cover_review_seeds(self) -> None:
        progress = LabProgress()
        for slug, _lab_type, _command, _module, _kinds in _CASES:
            for seed in (0, 1, 2, 3, 9):
                lab = registry.load_lab(slug, seed=seed)
                self.assertEqual(check_lab(lab), [], f"{slug} seed {seed}")
            lab = registry.load_lab(slug, seed=9)
            lab.record_success(progress)
            self.assertIn(9, progress.cleared_seeds[slug])
            self.assertTrue(progress.is_complete(slug))

    def test_coverage_lists_review_scenarios_as_drills(self) -> None:
        rows = {str(row["id"]): row for row in registry.coverage_rows()}
        expected = {
            "m02": "discovery-review",
            "m04": "a2a-boundary",
            "m06": "embedding-boundary",
            "m08": "supply-chain-audit",
            "m09": "deployment-hardening",
        }
        for module_id, slug in expected.items():
            self.assertEqual(rows[module_id]["status"], "drill")
            self.assertIn(slug, rows[module_id]["labs"])
        self.assertEqual(rows["m10"]["status"], "drill")
        self.assertIn("threat-model", rows["m10"]["labs"])
        self.assertEqual(rows["m11"]["status"], "drill")
        self.assertIn("capstone-assessment", rows["m11"]["labs"])


if __name__ == "__main__":
    unittest.main()
