"""
Mistral 7B Instruct provider.

Talks to any OpenAI-compatible chat-completions endpoint, so the SAME code runs
Mistral 7B Instruct either:
  * locally  — Ollama (http://localhost:11434/v1), vLLM, TGI, LM Studio
  * via API  — Mistral La Plateforme (https://api.mistral.ai/v1), HF, etc.

The instruct/[INST] formatting is handled server-side by the chat endpoint, so
system/user/assistant messages are passed through unchanged — existing system
prompts and templates are preserved verbatim.
"""
from __future__ import annotations

from typing import Iterator, List

from app.llm.base import LLMMessage, LLMProvider, LLMResult, estimate_tokens


class MistralProvider(LLMProvider):
    name = "mistral"

    def __init__(self, base_url: str, api_key: str, model: str, timeout: float = 60.0) -> None:
        from openai import OpenAI  # OpenAI-compatible client (already a dependency)

        # local servers usually need no key; the SDK requires a non-empty string
        self._client = OpenAI(base_url=base_url, api_key=api_key or "not-needed", timeout=timeout)
        self.model = model
        self.base_url = base_url

    def _to_messages(self, messages: List[LLMMessage]):
        out = []
        for m in messages:
            role = m.role if m.role in ("system", "user", "assistant") else "user"
            out.append({"role": role, "content": m.content})
        return out

    def generate(self, messages: List[LLMMessage], *, temperature=0.2, max_tokens=4096) -> LLMResult:
        resp = self._client.chat.completions.create(
            model=self.model, messages=self._to_messages(messages),
            temperature=temperature, max_tokens=max_tokens,
        )
        text = (resp.choices[0].message.content or "") if resp.choices else ""
        usage = getattr(resp, "usage", None)
        return LLMResult(
            text=text, model=self.model,
            prompt_tokens=getattr(usage, "prompt_tokens", 0) if usage else estimate_tokens(" ".join(m.content for m in messages)),
            completion_tokens=getattr(usage, "completion_tokens", 0) if usage else estimate_tokens(text),
            raw={"provider": "mistral", "base_url": self.base_url},
        )

    def stream(self, messages: List[LLMMessage], *, temperature=0.2, max_tokens=4096) -> Iterator[str]:
        stream = self._client.chat.completions.create(
            model=self.model, messages=self._to_messages(messages),
            temperature=temperature, max_tokens=max_tokens, stream=True,
        )
        for chunk in stream:
            if chunk.choices and chunk.choices[0].delta and chunk.choices[0].delta.content:
                yield chunk.choices[0].delta.content

    def ping(self) -> bool:
        """Best-effort reachability check for the inference endpoint."""
        try:
            self._client.models.list()
            return True
        except Exception:
            try:
                self._client.chat.completions.create(
                    model=self.model, messages=[{"role": "user", "content": "ping"}], max_tokens=1)
                return True
            except Exception:
                return False
