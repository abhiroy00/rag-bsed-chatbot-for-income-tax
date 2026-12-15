"""Provider abstraction: the RAG engine depends only on this interface."""
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Iterator


class LLMError(Exception):
    """Raised when the provider is unavailable. Never swallowed into a fallback model."""


@dataclass
class ChatMessage:
    role: str  # system|user|assistant
    content: str

    def as_dict(self) -> dict:
        return {"role": self.role, "content": self.content}


@dataclass
class LLMResponse:
    text: str
    model: str
    prompt_tokens: int = 0
    completion_tokens: int = 0


class LLMProvider(ABC):
    name: str

    @abstractmethod
    def chat(self, messages: list[ChatMessage], *, temperature: float = 0.1,
             max_tokens: int | None = None) -> LLMResponse: ...

    @abstractmethod
    def stream(self, messages: list[ChatMessage], *, temperature: float = 0.1,
               max_tokens: int | None = None) -> Iterator[str]: ...
