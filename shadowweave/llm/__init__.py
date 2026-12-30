"""Local LLM integration (LM Studio and Ollama)."""

from shadowweave.llm.client import (
    ChatMessage,
    ChatResult,
    LLMError,
    LMStudioClient,
    LocalLLMClient,
    ToolCall,
    check_connectivity,
    resolve_client,
)

__all__ = [
    "ChatMessage",
    "ChatResult",
    "LLMError",
    "LMStudioClient",
    "LocalLLMClient",
    "ToolCall",
    "check_connectivity",
    "resolve_client",
]
