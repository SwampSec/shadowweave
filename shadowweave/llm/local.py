# shadowweave/llm/local.py
"""OpenAI-compatible client for local LM Studio and Ollama inference.

Connects only to a loopback inference server the operator starts themselves.
No cloud APIs and no live targeting.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import requests
from dotenv import load_dotenv

# Cwd .env wins when both exist; the project file fills anything still unset.
_PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv()
load_dotenv(_PROJECT_ROOT / ".env")

DEFAULT_LMSTUDIO_URL = "http://localhost:1234/v1"
DEFAULT_OLLAMA_URL = "http://localhost:11434/v1"
DEFAULT_BASE_URL = DEFAULT_LMSTUDIO_URL
DEFAULT_TIMEOUT = 120
LOOPBACK_HOSTS = {"localhost", "127.0.0.1", "::1"}


class LLMError(RuntimeError):
    """Raised when the local inference server cannot complete a request."""


@dataclass
class ChatMessage:
    """A single message in a chat completion request."""

    role: str
    content: str
    name: str | None = None
    tool_call_id: str | None = None
    tool_calls: list[dict[str, Any]] | None = None

    def to_api(self) -> dict[str, Any]:
        """Serialize for the OpenAI-compatible chat API."""
        payload: dict[str, Any] = {"role": self.role, "content": self.content}
        if self.name:
            payload["name"] = self.name
        if self.tool_call_id:
            payload["tool_call_id"] = self.tool_call_id
        if self.tool_calls:
            payload["tool_calls"] = self.tool_calls
        return payload


@dataclass
class ToolCall:
    """One tool invocation requested by the model."""

    id: str
    name: str
    arguments: str


@dataclass
class ChatResult:
    """Assistant turn, including optional tool calls."""

    content: str
    tool_calls: list[ToolCall] = field(default_factory=list)
    raw_message: dict[str, Any] = field(default_factory=dict)


def _normalize_provider(value: str | None) -> str:
    raw = (value or os.getenv("SHADOWWEAVE_PROVIDER") or "lmstudio").strip().lower()
    if raw in {"lmstudio", "lm-studio", "lm_studio"}:
        return "lmstudio"
    if raw in {"ollama"}:
        return "ollama"
    if raw in {"auto"}:
        return "auto"
    raise LLMError(
        f"Unknown provider '{value}'. Use lmstudio, ollama, or auto."
    )


def default_base_url(provider: str) -> str:
    """Return the default OpenAI-compatible base URL for a provider."""
    if provider == "ollama":
        return os.getenv("OLLAMA_BASE_URL", DEFAULT_OLLAMA_URL)
    return os.getenv("LM_STUDIO_BASE_URL", DEFAULT_LMSTUDIO_URL)


def default_model(provider: str) -> str:
    """Return the configured chat model id, if any."""
    if provider == "ollama":
        return os.getenv("OLLAMA_MODEL", "") or os.getenv("SHADOWWEAVE_MODEL", "")
    return os.getenv("LM_STUDIO_MODEL", "") or os.getenv("SHADOWWEAVE_MODEL", "")


def default_embed_model(provider: str) -> str:
    """Return the configured embedding model id, if any."""
    specific = os.getenv("SHADOWWEAVE_EMBED_MODEL", "")
    if specific:
        return specific
    if provider == "ollama":
        return os.getenv("OLLAMA_EMBED_MODEL", "")
    return os.getenv("LM_STUDIO_EMBED_MODEL", "")


def assert_loopback_url(base_url: str) -> None:
    """Reject inference URLs that do not target the local machine."""
    parsed = urlparse(base_url)
    host = (parsed.hostname or "").lower()
    if host not in LOOPBACK_HOSTS:
        raise LLMError(
            f"Inference URL must target loopback (localhost/127.0.0.1), got '{base_url}'."
        )


@dataclass
class LocalLLMClient:
    """Thin wrapper around a local OpenAI-compatible REST API.

    Attributes:
        provider: ``lmstudio`` or ``ollama``.
        base_url: API root (``.../v1``).
        model: Chat model id; empty uses the server default / first loaded model.
        embed_model: Embedding model id; empty tries the chat model or server default.
        timeout: Request timeout in seconds.
    """

    provider: str = field(default_factory=lambda: _normalize_provider(None))
    base_url: str = ""
    model: str = ""
    embed_model: str = ""
    timeout: int = DEFAULT_TIMEOUT

    def __post_init__(self) -> None:
        self.provider = _normalize_provider(self.provider)
        if self.provider == "auto":
            self.provider = "lmstudio"
        if not self.base_url:
            self.base_url = default_base_url(self.provider)
        if not self.model:
            self.model = default_model(self.provider)
        if not self.embed_model:
            self.embed_model = default_embed_model(self.provider)
        assert_loopback_url(self.base_url)

    def _url(self, path: str) -> str:
        return f"{self.base_url.rstrip('/')}/{path.lstrip('/')}"

    def _label(self) -> str:
        return "Ollama" if self.provider == "ollama" else "LM Studio"

    def _unreachable_hint(self) -> str:
        if self.provider == "ollama":
            return (
                "Cannot reach Ollama. Install Ollama, run `ollama serve`, "
                "and pull a chat model (default API: http://localhost:11434/v1)."
            )
        return (
            "Cannot reach LM Studio. Start LM Studio, load a model, "
            "and enable the local server (default port 1234)."
        )

    def health_check(self) -> tuple[bool, str]:
        """Return ``(ok, message)`` after probing the local server."""
        try:
            resp = requests.get(self._url("models"), timeout=5)
            resp.raise_for_status()
            data = resp.json()
            models = data.get("data") or []
            if not models:
                return False, f"{self._label()} is up but no models are loaded."
            names = [m.get("id", "?") for m in models]
            active = self.model or names[0]
            if self.model and not _model_available(self.model, names):
                return False, (
                    f"Configured model '{self.model}' not loaded on {self._label()}. "
                    f"Available: {', '.join(names)}"
                )
            embed_note = ""
            if self.embed_model:
                if _model_available(self.embed_model, names):
                    embed_note = f" Embeddings: '{self.embed_model}'."
                else:
                    embed_note = (
                        f" Embedding model '{self.embed_model}' is not in the loaded list; "
                        "the lab will try it anyway and fall back to local hash embeddings if needed."
                    )
            return True, (
                f"Connected to {self._label()} — using model '{active}' "
                f"({len(names)} loaded).{embed_note}"
            )
        except requests.ConnectionError:
            return False, self._unreachable_hint()
        except requests.RequestException as exc:
            return False, f"{self._label()} probe failed: {exc}"
        except ValueError as exc:
            return False, f"{self._label()} returned non-JSON from /models: {exc}"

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
        result = self.chat_result(
            messages, temperature=temperature, max_tokens=max_tokens
        )
        if result.tool_calls and not result.content:
            raise LLMError(
                f"{self._label()} returned tool calls without text; "
                "use chat_result() for tool-calling sessions."
            )
        if not result.content:
            raise LLMError(f"{self._label()} returned empty assistant content.")
        return result.content

    def chat_result(
        self,
        messages: list[ChatMessage],
        *,
        temperature: float = 0.7,
        max_tokens: int = 1024,
        tools: list[dict[str, Any]] | None = None,
    ) -> ChatResult:
        """Send a chat request and return text plus any tool calls."""
        payload: dict[str, Any] = {
            "messages": [_message_payload(m) for m in messages],
            "temperature": temperature,
            "max_tokens": max_tokens,
            "stream": False,
        }
        model = self.model
        if not model:
            try:
                names = self.list_models()
                model = names[0] if names else ""
            except requests.RequestException:
                model = ""
        if model:
            payload["model"] = model
        if tools:
            payload["tools"] = tools
            payload["tool_choice"] = "auto"

        try:
            resp = requests.post(
                self._url("chat/completions"),
                json=payload,
                timeout=self.timeout,
            )
            resp.raise_for_status()
            body = resp.json()
        except requests.ConnectionError as exc:
            raise LLMError(self._unreachable_hint()) from exc
        except requests.RequestException as exc:
            raise LLMError(f"{self._label()} chat request failed: {exc}") from exc
        except ValueError as exc:
            raise LLMError(f"{self._label()} returned non-JSON chat response.") from exc

        choices = body.get("choices") or []
        if not choices:
            raise LLMError(f"{self._label()} returned no choices.")
        message = choices[0].get("message") or {}
        content = message.get("content")
        text = "" if content is None else str(content).strip()
        tool_calls = _parse_tool_calls(message.get("tool_calls") or [])
        if not text and not tool_calls:
            raise LLMError(f"{self._label()} returned empty assistant content.")
        return ChatResult(content=text, tool_calls=tool_calls, raw_message=message)

    def embed(self, texts: list[str]) -> list[list[float]]:
        """Return embedding vectors for ``texts`` from the local server."""
        if not texts:
            return []
        payload: dict[str, Any] = {"input": texts}
        model = self.embed_model or self.model
        if model:
            payload["model"] = model
        try:
            resp = requests.post(
                self._url("embeddings"),
                json=payload,
                timeout=self.timeout,
            )
            resp.raise_for_status()
            body = resp.json()
        except requests.ConnectionError as exc:
            raise LLMError(self._unreachable_hint()) from exc
        except requests.RequestException as exc:
            raise LLMError(
                f"{self._label()} embeddings request failed: {exc}. "
                "Load an embedding model or set SHADOWWEAVE_EMBED_MODEL."
            ) from exc
        except ValueError as exc:
            raise LLMError(f"{self._label()} returned non-JSON embeddings.") from exc

        rows = body.get("data") or []
        if len(rows) != len(texts):
            raise LLMError(
                f"{self._label()} returned {len(rows)} embeddings for {len(texts)} inputs."
            )
        ordered = sorted(rows, key=lambda row: int(row.get("index", 0)))
        vectors: list[list[float]] = []
        for row in ordered:
            vec = row.get("embedding")
            if not isinstance(vec, list) or not vec:
                raise LLMError(f"{self._label()} returned an empty embedding vector.")
            vectors.append([float(x) for x in vec])
        return vectors


def resolve_client(
    *,
    provider: str | None = None,
    base_url: str | None = None,
    model: str | None = None,
    embed_model: str | None = None,
) -> LocalLLMClient:
    """Build a client, optionally auto-detecting LM Studio vs Ollama."""
    requested = _normalize_provider(provider)
    if requested != "auto":
        client = LocalLLMClient(
            provider=requested,
            base_url=base_url or default_base_url(requested),
            model=model or default_model(requested),
            embed_model=embed_model or default_embed_model(requested),
        )
        return client

    errors: list[str] = []
    for candidate in ("lmstudio", "ollama"):
        client = LocalLLMClient(
            provider=candidate,
            base_url=base_url or default_base_url(candidate),
            model=model or default_model(candidate),
            embed_model=embed_model or default_embed_model(candidate),
        )
        ok, message = client.health_check()
        if ok:
            return client
        errors.append(message)
    raise LLMError(
        "No local inference server responded.\n- " + "\n- ".join(errors)
    )


def check_connectivity(
    *,
    provider: str | None = None,
    base_url: str | None = None,
    model: str | None = None,
    embed_model: str | None = None,
) -> tuple[bool, str, LocalLLMClient | None]:
    """Probe the configured provider and return ``(ok, message, client)``."""
    try:
        requested = _normalize_provider(provider)
        if requested == "auto":
            client = resolve_client(
                provider="auto",
                base_url=base_url,
                model=model,
                embed_model=embed_model,
            )
            ok, message = client.health_check()
            return ok, message, client if ok else None
        client = LocalLLMClient(
            provider=requested,
            base_url=base_url or default_base_url(requested),
            model=model or default_model(requested),
            embed_model=embed_model or default_embed_model(requested),
        )
        ok, message = client.health_check()
        return ok, message, client if ok else None
    except LLMError as exc:
        return False, str(exc), None


def _model_available(wanted: str, names: list[str]) -> bool:
    """Match Ollama ids with or without the ``:latest`` tag."""
    if wanted in names:
        return True
    aliases = {wanted, f"{wanted}:latest", wanted.removesuffix(":latest")}
    return any(name in aliases or name.removesuffix(":latest") == wanted.removesuffix(":latest") for name in names)


def _message_payload(message: Any) -> dict[str, Any]:
    """Serialize a chat message, including the original labs' ChatMessage."""
    if hasattr(message, "to_api"):
        return message.to_api()
    return {"role": message.role, "content": message.content}


def _parse_tool_calls(raw: list[Any]) -> list[ToolCall]:
    calls: list[ToolCall] = []
    for idx, item in enumerate(raw):
        if not isinstance(item, dict):
            continue
        fn = item.get("function") or {}
        name = str(fn.get("name") or item.get("name") or "")
        if not name:
            continue
        arguments = fn.get("arguments", item.get("arguments", "{}"))
        if not isinstance(arguments, str):
            import json

            arguments = json.dumps(arguments)
        calls.append(
            ToolCall(
                id=str(item.get("id") or f"call_{idx}"),
                name=name,
                arguments=arguments,
            )
        )
    return calls
