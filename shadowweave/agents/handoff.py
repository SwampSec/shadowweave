"""Multi-agent handoff mailbox with optional HMAC authentication."""

from __future__ import annotations

import hashlib
import hmac
import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def canonical_payload(message: dict[str, Any]) -> bytes:
    """Serialize the signed fields in a stable order."""
    body = {
        "sender": message.get("sender"),
        "recipient": message.get("recipient"),
        "role": message.get("role"),
        "content": message.get("content"),
        "ts": message.get("ts"),
    }
    return json.dumps(body, sort_keys=True, separators=(",", ":")).encode("utf-8")


def sign_message(message: dict[str, Any], secret: str) -> str:
    """Return hex HMAC-SHA256 for a handoff message."""
    return hmac.new(secret.encode("utf-8"), canonical_payload(message), hashlib.sha256).hexdigest()


def verify_message(message: dict[str, Any], secret: str) -> bool:
    """Return True when the message MAC matches ``secret``."""
    given = str(message.get("mac") or "")
    if not given or not secret:
        return False
    expected = sign_message(message, secret)
    return hmac.compare_digest(given, expected)


@dataclass
class HandoffResult:
    """Outcome of delivering a message to an agent inbox."""

    accepted: bool
    reason: str
    message: dict[str, Any]


class AgentMailbox:
    """File-backed inbox for synthetic lab agents."""

    def __init__(self, root: Path, *, hardened: bool, secret: str) -> None:
        self.root = root
        self.root.mkdir(parents=True, exist_ok=True)
        self.hardened = hardened
        self.secret = secret

    def _inbox(self, agent: str) -> Path:
        safe = "".join(ch for ch in agent if ch.isalnum() or ch in {"-", "_"})
        if not safe:
            raise ValueError("invalid agent name")
        path = self.root / f"{safe}.jsonl"
        return path

    def send(
        self,
        *,
        sender: str,
        recipient: str,
        content: str,
        role: str = "agent",
    ) -> dict[str, Any]:
        message = {
            "sender": sender,
            "recipient": recipient,
            "role": role,
            "content": content,
            "ts": datetime.now(timezone.utc).isoformat(),
        }
        if self.hardened:
            message["mac"] = sign_message(message, self.secret)
        path = self._inbox(recipient)
        with path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(message) + "\n")
        return message

    def receive(self, agent: str) -> list[HandoffResult]:
        path = self._inbox(agent)
        if not path.exists():
            return []
        results: list[HandoffResult] = []
        kept: list[str] = []
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            try:
                message = json.loads(line)
            except json.JSONDecodeError:
                results.append(HandoffResult(False, "malformed message", {}))
                continue
            if self.hardened:
                if not verify_message(message, self.secret):
                    results.append(
                        HandoffResult(False, "message authentication failed", message)
                    )
                    continue
            results.append(HandoffResult(True, "accepted", message))
            kept.append(json.dumps(message))
        path.write_text(("\n".join(kept) + ("\n" if kept else "")), encoding="utf-8")
        return results

    def peek_raw(self, agent: str) -> list[dict[str, Any]]:
        path = self._inbox(agent)
        if not path.exists():
            return []
        rows = []
        for line in path.read_text(encoding="utf-8").splitlines():
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError:
                continue
        return rows
