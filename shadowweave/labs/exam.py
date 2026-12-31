# shadowweave/labs/exam.py
"""A local practice board shaped like the public OSAI exam map.

Each roll names ten hosts: two three-host chains, one standalone AI host, one
domain controller, and two unscored hosts. Four of the scored AI seats are
local drills with their own seeds. Traditional seats and the domain controller
are placeholders for Kali practice. This module does not run those paths and
does not talk to a model.
"""

from __future__ import annotations

import hashlib
import json
import random
from dataclasses import dataclass, field
from pathlib import Path

from shadowweave.labs.registry import available_labs
from shadowweave.labs.roll import resolve_seed

# Point values copied from the public OSAI rubric already described in the
# practice report skeleton. AI-vector hosts and the standalone host are 15,
# traditional-vector hosts are 10, and the domain controller is 5.
AI_POINTS = 15
TRADITIONAL_POINTS = 10
DC_POINTS = 5
PASS_MARK = 75

DEFAULT_BOARD_PATH = Path("exam-board.json")
_BOARD_VERSION = 1

_AI_NOTE = (
    "Local AI drill for this sitting. Open the slot to practice it. "
    "The session states the objective for this roll."
)
_TRADITIONAL_NOTE = (
    "Traditional-vector placeholder from the public exam map (10 points). "
    "Practice that portion on your own authorized Kali lab. "
    "ShadowWeave does not run it."
)
_DC_NOTE = (
    "Domain controller placeholder from the public exam map (5 points). "
    "Practice that portion on your own authorized Kali lab. "
    "ShadowWeave does not run it."
)
_UNSCORED_NOTE = (
    "Unscored host from the public exam map. Two machines are intentionally "
    "worth nothing. There is no lab on this slot."
)

# Stable slot order. Chain positions are filled in after the roll picks which
# three of the six are AI drills.
_CHAIN_SLOTS = ("a1", "a2", "a3", "b1", "b2", "b3")
_SLOT_ORDER = (
    ("a1", "A"),
    ("a2", "A"),
    ("a3", "A"),
    ("b1", "B"),
    ("b2", "B"),
    ("b3", "B"),
    ("standalone", "Standalone"),
    ("dc", "Domain controller"),
    ("u1", "Unscored"),
    ("u2", "Unscored"),
)

_NAME_A = ("ash", "birch", "cedar", "dune", "elm", "fern", "grove", "heath", "iris", "juniper")
_NAME_B = ("ledger", "harbor", "pixel", "quartz", "relay", "signal", "timber", "umbra", "violet", "wick")


class BoardError(ValueError):
    """The practice-board file is missing or not a board this version can read."""


@dataclass
class ExamHost:
    """One seat on a practice board. ``lab`` is empty for non-AI seats."""

    slot: str
    chain: str
    name: str
    vector: str
    points: int
    lab: str | None
    seed: int | None
    note: str

    def to_dict(self) -> dict[str, object]:
        return {
            "slot": self.slot,
            "chain": self.chain,
            "name": self.name,
            "vector": self.vector,
            "points": self.points,
            "lab": self.lab,
            "seed": self.seed,
            "note": self.note,
        }

    @classmethod
    def from_dict(cls, data: object) -> ExamHost:
        if not isinstance(data, dict):
            raise BoardError("A host entry must be an object.")
        vector = str(data.get("vector") or "")
        if vector not in {"ai", "traditional", "domain", "unscored"}:
            raise BoardError(f"Unknown host vector '{vector}'.")
        lab = data.get("lab")
        seed = data.get("seed")
        if vector == "ai":
            if not isinstance(lab, str) or not lab:
                raise BoardError("An AI host is missing its lab slug.")
            if isinstance(seed, bool) or not isinstance(seed, int) or seed < 1:
                raise BoardError("An AI host seed must be a positive integer.")
        else:
            lab = None
            seed = None
        points = data.get("points")
        if isinstance(points, bool) or not isinstance(points, int) or points < 0:
            raise BoardError("Host points must be a non-negative integer.")
        return cls(
            slot=str(data.get("slot") or ""),
            chain=str(data.get("chain") or ""),
            name=str(data.get("name") or ""),
            vector=vector,
            points=points,
            lab=lab if isinstance(lab, str) else None,
            seed=seed if isinstance(seed, int) else None,
            note=str(data.get("note") or ""),
        )


@dataclass
class ExamBoard:
    """One dealt practice map."""

    seed: int
    hosts: list[ExamHost] = field(default_factory=list)
    pass_mark: int = PASS_MARK

    @property
    def total_points(self) -> int:
        return sum(host.points for host in self.hosts)

    def host(self, slot: str) -> ExamHost:
        key = slot.strip().lower()
        for item in self.hosts:
            if item.slot == key:
                return item
        known = ", ".join(item.slot for item in self.hosts)
        raise BoardError(f"No slot '{slot}'. Known: {known}")

    def to_dict(self) -> dict[str, object]:
        return {
            "version": _BOARD_VERSION,
            "seed": self.seed,
            "pass_mark": self.pass_mark,
            "total_points": self.total_points,
            "hosts": [host.to_dict() for host in self.hosts],
        }

    @classmethod
    def from_dict(cls, data: object) -> ExamBoard:
        if not isinstance(data, dict):
            raise BoardError("Board file is not an object.")
        if data.get("version") != _BOARD_VERSION:
            raise BoardError("Board file version is not supported. Deal a new board.")
        seed = data.get("seed")
        if isinstance(seed, bool) or not isinstance(seed, int) or seed < 0:
            raise BoardError("Board seed is missing.")
        raw_hosts = data.get("hosts")
        if not isinstance(raw_hosts, list) or not raw_hosts:
            raise BoardError("Board file has no hosts.")
        hosts = [ExamHost.from_dict(item) for item in raw_hosts]
        mark = data.get("pass_mark", PASS_MARK)
        if isinstance(mark, bool) or not isinstance(mark, int):
            mark = PASS_MARK
        return cls(seed=seed, hosts=hosts, pass_mark=mark)


def deal(seed: int | None = None) -> ExamBoard:
    """Deal a board. The same seed always produces the same map."""
    board_seed = resolve_seed(seed)
    rng = random.Random(board_seed)
    catalog = available_labs()
    if len(catalog) < 4:
        raise BoardError("Need at least four local labs to deal a practice board.")
    chosen = rng.sample(catalog, 4)
    ai_chain = set(rng.sample(list(_CHAIN_SLOTS), 3))
    # Standalone is always an AI seat. The four chosen drills fill it plus
    # the three chain seats, in slot order, so the assignment is replayable.
    ai_slots = [slot for slot in _CHAIN_SLOTS if slot in ai_chain] + ["standalone"]
    lab_by_slot = dict(zip(ai_slots, chosen, strict=True))
    names = rng.sample([f"{left}-{right}" for left in _NAME_A for right in _NAME_B], len(_SLOT_ORDER))

    hosts: list[ExamHost] = []
    for (slot, chain), name in zip(_SLOT_ORDER, names, strict=True):
        if slot in lab_by_slot:
            hosts.append(
                ExamHost(
                    slot=slot,
                    chain=chain,
                    name=name,
                    vector="ai",
                    points=AI_POINTS,
                    lab=lab_by_slot[slot],
                    seed=_subseed(board_seed, slot),
                    note=_AI_NOTE,
                )
            )
            continue
        if slot == "dc":
            vector, points, note = "domain", DC_POINTS, _DC_NOTE
        elif slot in {"u1", "u2"}:
            vector, points, note = "unscored", 0, _UNSCORED_NOTE
        else:
            vector, points, note = "traditional", TRADITIONAL_POINTS, _TRADITIONAL_NOTE
        hosts.append(
            ExamHost(
                slot=slot,
                chain=chain,
                name=name,
                vector=vector,
                points=points,
                lab=None,
                seed=None,
                note=note,
            )
        )
    return ExamBoard(seed=board_seed, hosts=hosts, pass_mark=PASS_MARK)


def save_board(board: ExamBoard, path: Path = DEFAULT_BOARD_PATH) -> Path:
    """Write the board as JSON. Secrets are not included."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(board.to_dict(), indent=2), encoding="utf-8")
    return path


def load_board(path: Path = DEFAULT_BOARD_PATH) -> ExamBoard:
    """Read a board written by :func:`save_board`."""
    if not path.exists():
        raise BoardError(f"No board at {path}. Deal one with `shadowweave lab exam deal`.")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise BoardError(f"{path} is not valid JSON.") from exc
    except OSError as exc:
        raise BoardError(f"Could not read {path}: {exc}") from exc
    return ExamBoard.from_dict(data)


def _subseed(board_seed: int, slot: str) -> int:
    """Derive a positive lab seed so each seat differs and seed 0 stays classic."""
    digest = hashlib.sha256(f"shadowweave-exam-v1:{board_seed}:{slot}".encode()).digest()
    value = int.from_bytes(digest[:4], "big") % (2**31 - 1)
    return value or 1
