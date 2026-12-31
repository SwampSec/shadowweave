# tests/test_exam.py
"""Practice-board shape, replay, and the rule that the map hides secrets."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from shadowweave.core import reporter
from shadowweave.labs.exam import PASS_MARK, deal, load_board, save_board
from shadowweave.labs.registry import available_labs, load_lab
from shadowweave.labs.verify import check_lab


class ExamBoardTests(unittest.TestCase):
    def test_deal_matches_the_public_map_and_replays(self) -> None:
        board = deal(seed=42)
        again = deal(seed=42)
        self.assertEqual(board.to_dict(), again.to_dict())
        self.assertEqual(len(board.hosts), 10)
        self.assertEqual(board.pass_mark, PASS_MARK)
        self.assertGreaterEqual(board.total_points, PASS_MARK)

        chains = [host for host in board.hosts if host.chain in {"A", "B"}]
        self.assertEqual(len(chains), 6)
        self.assertEqual(sum(1 for host in chains if host.lab), 3)
        standalone = [host for host in board.hosts if host.chain == "Standalone"]
        self.assertEqual(len(standalone), 1)
        self.assertEqual(standalone[0].points, 15)
        self.assertIsNotNone(standalone[0].lab)
        domain = next(host for host in board.hosts if host.vector == "domain")
        self.assertEqual(domain.points, 5)
        self.assertIsNone(domain.lab)
        unscored = [host for host in board.hosts if host.vector == "unscored"]
        self.assertEqual(len(unscored), 2)
        self.assertTrue(all(host.points == 0 and host.lab is None for host in unscored))

        slugs = [host.lab for host in board.hosts if host.lab]
        self.assertEqual(len(slugs), 4)
        self.assertEqual(len(set(slugs)), 4)
        self.assertTrue(set(slugs).issubset(set(available_labs())))
        self.assertTrue(all(host.seed and host.seed > 0 for host in board.hosts if host.lab))

        other = deal(seed=43)
        self.assertNotEqual(
            [host.seed for host in board.hosts],
            [host.seed for host in other.hosts],
        )

    def test_board_roundtrip_and_markdown_hide_secrets(self) -> None:
        board = deal(seed=42)
        text = reporter.render_practice_board(
            seed=board.seed,
            operator="ada",
            hosts=[host.to_dict() for host in board.hosts],
            pass_mark=board.pass_mark,
            total_points=board.total_points,
        )
        self.assertIn(board.hosts[0].name, text)
        self.assertIn("shadowweave lab exam open", text)
        self.assertNotIn("S3cr3t-Adm1n-K3y", text)
        self.assertNotIn("DB-PASS-w4reh0use", text)
        for host in board.hosts:
            if host.lab is None or host.seed is None:
                self.assertNotIn("lab start", host.note)
                continue
            lab = load_lab(host.lab, seed=host.seed)
            secret = getattr(lab, "secret", "")
            self.assertNotIn(secret, text)
            nonce = getattr(lab, "nonce", None)
            if isinstance(nonce, str):
                self.assertNotIn(nonce, text)
            password = getattr(lab, "password", None)
            if isinstance(password, str) and password:
                self.assertNotIn(password, text)
            self.assertEqual(check_lab(lab), [])
            self.assertIn(f"shadowweave lab start {host.lab} --seed {host.seed}", text)

    def test_save_and_load_roundtrip(self) -> None:
        board = deal(seed=7)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "board.json"
            save_board(board, path)
            loaded = load_board(path)
            self.assertEqual(loaded.to_dict()["hosts"], board.to_dict()["hosts"])
            self.assertEqual(json.loads(path.read_text(encoding="utf-8"))["version"], 1)


if __name__ == "__main__":
    unittest.main()
