"""Capa de abstracción del LLM. Hoy OpenAI gpt-6-luna; puede migrar sin tocar workers."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol


@dataclass
class Message:
    role: str  # system | user | assistant | tool
    content: str
    tool_call_id: str | None = None
    tool_calls: list[dict[str, Any]] = field(default_factory=list)


@dataclass
class Tool:
    name: str
    description: str
    parameters: dict[str, Any]


@dataclass
class LLMResponse:
    content: str | None
    tool_calls: list[dict[str, Any]]
    raw: Any = None


class LLMProvider(Protocol):
    async def complete(self, messages: list[Message], tools: list[Tool]) -> LLMResponse: ...


class OpenAIProvider:
    """Implementación por defecto. Compatible con cualquier endpoint OpenAI-like."""

    def __init__(self, api_key: str, base_url: str, model: str) -> None:
        self.api_key = api_key
        self.base_url = base_url
        self.model = model

    async def complete(self, messages: list[Message], tools: list[Tool]) -> LLMResponse:
        # TODO: implementar con openai.AsyncOpenAI
        raise NotImplementedError


def get_provider() -> LLMProvider:
    from agenta_whatsapp.config import settings

    return OpenAIProvider(
        api_key=settings.llm_api_key,
        base_url=settings.llm_base_url,
        model=settings.llm_model,
    )
