"""LLM provider abstraction (provider-agnostic, ReAct-style tool protocol)."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, Iterator, List, Optional


@dataclass
class LLMMessage:
    role: str      # system | user | assistant | tool
    content: str


@dataclass
class LLMResult:
    text: str
    model: str
    prompt_tokens: int = 0
    completion_tokens: int = 0
    raw: Dict[str, Any] = field(default_factory=dict)

    @property
    def total_tokens(self) -> int:
        return self.prompt_tokens + self.completion_tokens


class LLMProvider:
    name: str = "base"
    model: str = "base"

    def generate(
        self,
        messages: List[LLMMessage],
        *,
        temperature: float = 0.7,
        max_tokens: int = 1024,
    ) -> LLMResult:
        raise NotImplementedError

    def stream(
        self,
        messages: List[LLMMessage],
        *,
        temperature: float = 0.7,
        max_tokens: int = 1024,
    ) -> Iterator[str]:
        """Default streaming = yield the whole result once (providers override)."""
        result = self.generate(messages, temperature=temperature, max_tokens=max_tokens)
        yield result.text


def estimate_tokens(text: str) -> int:
    """Cheap heuristic token count (~4 chars/token). Good enough for the lab."""
    if not text:
        return 0
    return max(1, len(text) // 4)
