# shadowweave/llm/client.py
"""OpenAI-compatible client for LM Studio (local inference only).

Connects to a locally running LM Studio server. No cloud APIs, no live
targeting — the operator must start LM Studio and load a model themselves.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import requests
from dotenv import load_dotenv

# Cwd .env wins when both exist; the project file fills anything still unset
# so `shadowweave` works when launched outside the repo.
_PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv()
load_dotenv(_PROJECT_ROOT / ".env")

DEFAULT_BASE_URL = "http://localhost:1234/v1"
DEFAULT_TIMEOUT = 120


@dataclass
class ChatMessage:
    """A single message in a chat completion request."""

    role: str
    content: str


@dataclass
class LMStudioClient:
    """Thin wrapper around LM Studio's OpenAI-compatible REST API.

    Attributes:
        base_url: API root (typically ``http://localhost:1234/v1``).
        model: Model id as reported by ``/v1/models``; empty uses server default.
        timeout: Request timeout in seconds.
    """

    base_url: str = field(default_factory=lambda: os.getenv("LM_STUDIO_BASE_URL", DEFAULT_BASE_URL))
    model: str = field(default_factory=lambda: os.getenv("LM_STUDIO_MODEL", ""))
    timeout: int = DEFAULT_TIMEOUT

    def _url(self, path: str) -> str:
        return f"{self.base_url.rstrip('/')}/{path.lstrip('/')}"

    def health_check(self) -> tuple[bool, str]:
        """Return ``(ok, message)`` after probing the local server."""
        try:
            resp = requests.get(self._url("models"), timeout=5)
            resp.raise_for_status()
            data = resp.json()
            models = data.get("data") or []
            if not models:
                return False, "LM Studio is up but no models are loaded."
            names = [m.get("id", "?") for m in models]
            active = self.model or names[0]
            if self.model and self.model not in names:
                return False, (
                    f"Configured model '{self.model}' not loaded. "
                    f"Available: {', '.join(names)}"
                )
            return True, f"Connected — using model '{active}' ({len(names)} loaded)."
        except requests.ConnectionError:
            return False, (
                "Cannot reach LM Studio. Start LM Studio, load a model, "
                "and enable the local server (default port 1234)."
            )
        except requests.RequestException as exc:
            return False, f"LM Studio probe failed: {exc}"

    def list_models(self) -> list[str]:
        """Return loaded model ids from the local server."""
        resp = requests.get(self._url("models"), timeout=self.timeout)
        resp.raise_for_status()
        return [m.get("id", "") for m in resp.json().get("data", []) if m.get("id")]

    def chat(
        self,
        messages: list[ChatMessage],
        *,
        temperature: float = 0.7,
        max_tokens: int = 1024,
    ) -> str:
        """Send a chat completion request and return the assistant text."""
        payload: dict[str, Any] = {
            "messages": [{"role": m.role, "content": m.content} for m in messages],
            "temperature": temperature,
            "max_tokens": max_tokens,
            "stream": False,
        }
        if self.model:
            payload["model"] = self.model

        resp = requests.post(
            self._url("chat/completions"),
            json=payload,
            timeout=self.timeout,
        )
        resp.raise_for_status()
        body = resp.json()
        choices = body.get("choices") or []
        if not choices:
            raise RuntimeError("LM Studio returned no choices.")
        content = choices[0].get("message", {}).get("content")
        if content is None:
            raise RuntimeError("LM Studio returned empty assistant content.")
        return str(content).strip()
