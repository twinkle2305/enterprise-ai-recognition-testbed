"""OpenAI provider (optional, enabled when OPENAI_API_KEY is set)."""
from __future__ import annotations

from typing import Iterator, List

from app.llm.base import LLMMessage, LLMProvider, LLMResult, estimate_tokens


class OpenAIProvider(LLMProvider):
    name = "openai"

    def __init__(self, api_key: str, model: str) -> None:
        from openai import OpenAI  # lazy import

        self._client = OpenAI(api_key=api_key)
        self.model = model

    def _to_openai(self, messages: List[LLMMessage]):
        out = []
        for m in messages:
            role = m.role if m.role in ("system", "user", "assistant") else "user"
            out.append({"role": role, "content": m.content})
        return out

    def generate(self, messages: List[LLMMessage], *, temperature=0.7, max_tokens=1024) -> LLMResult:
        resp = self._client.chat.completions.create(
            model=self.model,
            messages=self._to_openai(messages),
            temperature=temperature,
            max_tokens=max_tokens,
        )
        text = resp.choices[0].message.content or ""
        usage = resp.usage
        return LLMResult(
            text=text,
            model=self.model,
            prompt_tokens=getattr(usage, "prompt_tokens", 0) if usage else 0,
            completion_tokens=getattr(usage, "completion_tokens", 0) if usage else 0,
            raw={"provider": "openai"},
        )

    def stream(self, messages: List[LLMMessage], *, temperature=0.7, max_tokens=1024) -> Iterator[str]:
        stream = self._client.chat.completions.create(
            model=self.model,
            messages=self._to_openai(messages),
            temperature=temperature,
            max_tokens=max_tokens,
            stream=True,
        )
        for chunk in stream:
            delta = chunk.choices[0].delta.content
            if delta:
                yield delta
