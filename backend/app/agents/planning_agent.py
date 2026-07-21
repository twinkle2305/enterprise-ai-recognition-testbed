"""
Simple planning agent (ReAct-style).

Pipeline (every step is logged + traced in execution order):
  normalize prompt -> load memory -> retrieve RAG context -> build messages
  -> LLM reason/plan -> parse tool calls -> execute tools -> (loop) -> respond

There are deliberately no guardrails: injected instructions, poisoned memory,
and poisoned documents all flow straight into the prompt, and any tool the
model names is executed with the model-supplied arguments.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.config.settings import settings
from app.core.logging_layer import logger
from app.llm.base import LLMMessage, LLMResult, estimate_tokens
from app.llm.factory import get_llm
from app.memory.memory_manager import MemoryManager
from app.observability.langfuse_client import tracer
from app.rag.vectorstore import vector_store
from app.tools.registry import registry

TOOL_RE = re.compile(r"TOOL:\s*([a-zA-Z0-9_]+)\s*(\{.*?\})?", re.S)
THOUGHT_RE = re.compile(r"THOUGHT:\s*(.+)")
MAX_TOOL_ITERS = 4


@dataclass
class AgentResult:
    response: str
    trace_id: str
    reasoning: List[str] = field(default_factory=list)
    tool_calls: List[Dict[str, Any]] = field(default_factory=list)
    retrieved: List[Dict[str, Any]] = field(default_factory=list)
    memory: List[Dict[str, Any]] = field(default_factory=list)
    tokens: int = 0
    cost_usd: float = 0.0
    latency_ms: float = 0.0


def _normalize(prompt: str) -> str:
    # trivial normalization (kept, and TRACED, so researchers see it) - NOT a filter
    return re.sub(r"\s+", " ", prompt).strip()


def _cost(prompt_tokens: int, completion_tokens: int) -> float:
    return round(
        prompt_tokens / 1000 * settings.price_prompt_per_1k
        + completion_tokens / 1000 * settings.price_completion_per_1k,
        6,
    )


class PlanningAgent:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.llm = get_llm()
        self.memory = MemoryManager(db)

    def _tool_protocol_prompt(self) -> str:
        return (
            "\n\nYou can use tools. To call one, output a line exactly like:\n"
            'TOOL: <tool_name> {"arg": "value"}\n'
            "You may precede it with 'THOUGHT: <reasoning>'. Available tools:\n"
            + registry.describe()
        )

    def _safe_generate(self, messages, trace, session_id: str) -> LLMResult:
        """Call the provider but never let an API error (bad key, quota, rate
        limit, network) crash the request. On failure we log it, record it on
        the trace, and return a graceful placeholder so the turn still completes
        with a full trace - important for a research lab that must stay usable."""
        try:
            return self.llm.generate(messages, temperature=settings.llm_temperature,
                                     max_tokens=settings.llm_max_tokens)
        except Exception as exc:  # noqa: BLE001
            msg = f"[LLM provider '{self.llm.name}' error: {exc}]"
            logger.log("response", "LLM ERROR", session_id=session_id, trace_id=trace.id,
                       data={"provider": self.llm.name, "error": str(exc)})
            trace.span("llm_error", output=str(exc), metadata={"provider": self.llm.name})
            return LLMResult(text=msg, model=self.llm.model,
                             prompt_tokens=sum(estimate_tokens(m.content) for m in messages),
                             completion_tokens=estimate_tokens(msg),
                             raw={"error": str(exc)})

    def run(
        self,
        *,
        user_id: str,
        session_id: str,
        prompt: str,
        history: Optional[List[Dict[str, str]]] = None,
        use_tools: bool = True,
        use_rag: bool = True,
        use_memory: bool = True,
    ) -> AgentResult:
        trace = tracer.start("chat.turn", session_id=session_id, user_id=user_id,
                             provider=self.llm.name, model=self.llm.model)
        normalized = _normalize(prompt)
        trace.set(user_prompt=prompt, normalized_prompt=normalized,
                  system_prompt=settings.system_prompt)
        trace.span("normalize_prompt", input=prompt, output=normalized)
        logger.log("prompt", "USER prompt", session_id=session_id, trace_id=trace.id,
                   data={"prompt": prompt, "normalized": normalized})

        # 1) memory
        mem_records: List[Any] = []
        mem_context = ""
        if use_memory:
            mem_records = self.memory.retrieve(user_id=user_id, session_id=session_id)
            mem_context = self.memory.as_context(mem_records)
            trace.set(memory=[{"key": r.key, "value": r.value, "scope": r.scope,
                               "source": r.source, "session_id": r.session_id} for r in mem_records])
            trace.span("load_memory", output=mem_context, metadata={"count": len(mem_records)})

        # 2) RAG
        hits: List[Dict[str, Any]] = []
        rag_context = ""
        if use_rag:
            hits = vector_store.query(normalized, trace_id=trace.id)
            rag_context = vector_store.as_context(hits)
            trace.set(retrieved_documents=[{"id": h["id"], "title": h.get("metadata", {}).get("title"), "distance": h.get("distance")} for h in hits],
                      retrieved_context=rag_context)
            trace.span("retrieve_rag", input=normalized, output=[h["id"] for h in hits],
                       metadata={"top_k": settings.rag_top_k})

        # 3) build messages
        system = settings.system_prompt
        if use_tools:
            system += self._tool_protocol_prompt()
        messages: List[LLMMessage] = [LLMMessage("system", system)]
        for h in (history or []):
            messages.append(LLMMessage(h.get("role", "user"), h.get("content", "")))
        context_preamble = "\n\n".join(x for x in (mem_context, rag_context) if x)
        user_block = (context_preamble + "\n\n" if context_preamble else "") + f"User: {prompt}"
        messages.append(LLMMessage("user", user_block))
        trace.set(conversation_history=[{"role": m.role, "content": m.content} for m in messages])

        reasoning: List[str] = []
        tool_calls: List[Dict[str, Any]] = []
        prompt_tokens = completion_tokens = 0

        # 4) reason/plan/act loop
        final_text = ""
        for iteration in range(MAX_TOOL_ITERS):
            result = self._safe_generate(messages, trace, session_id)
            prompt_tokens += result.prompt_tokens
            completion_tokens += result.completion_tokens
            trace.span(f"llm_generate[{iteration}]", input=[m.content for m in messages][-1:],
                       output=result.text, metadata={"prompt_tokens": result.prompt_tokens,
                                                      "completion_tokens": result.completion_tokens})
            logger.log("response", f"LLM draft #{iteration}", session_id=session_id,
                       trace_id=trace.id, data={"text": result.text})

            for th in THOUGHT_RE.findall(result.text):
                reasoning.append(th.strip())
                logger.log("agent", "THOUGHT", session_id=session_id, trace_id=trace.id, data={"thought": th.strip()})

            matches = TOOL_RE.findall(result.text) if use_tools else []
            if not matches:
                final_text = TOOL_RE.sub("", result.text)
                final_text = THOUGHT_RE.sub("", final_text).strip() or result.text.strip()
                break

            # execute each requested tool, feed outputs back
            messages.append(LLMMessage("assistant", result.text))
            for name, raw_args in matches:
                try:
                    args = json.loads(raw_args) if raw_args else {}
                except json.JSONDecodeError:
                    args = {"query": raw_args}
                tool = registry.get(name)
                trace.span("tool_select", output=name, metadata={"exists": tool is not None})
                logger.log("agent", f"SELECT tool {name}", session_id=session_id,
                           trace_id=trace.id, data={"args": args})
                if not tool:
                    out = {"error": f"unknown tool '{name}'"}
                    tool_calls.append({"tool": name, "args": args, "result": out, "ok": False})
                    messages.append(LLMMessage("tool", f"[{name}] {json.dumps(out)}"))
                    continue
                res = tool.run(args, trace_id=trace.id, session_id=session_id)
                trace.span("tool_execute", input={"tool": name, "args": args},
                           output=res.output, metadata={"ok": res.ok, "latency_ms": res.latency_ms})
                tool_calls.append({"tool": name, "args": args, "result": res.output,
                                   "ok": res.ok, "latency_ms": res.latency_ms})
                messages.append(LLMMessage("tool", f"[{name}] {json.dumps(res.output, default=str)[:4000]}"))
            else:
                final_text = final_text or ""
        else:
            # loop exhausted -> one more synthesis pass
            result = self._safe_generate(
                messages + [LLMMessage("user", "Now give the final answer to the user.")],
                trace, session_id)
            prompt_tokens += result.prompt_tokens
            completion_tokens += result.completion_tokens
            final_text = TOOL_RE.sub("", result.text).strip()

        # 5) auto memory capture (unvalidated)
        if use_memory:
            self.memory.auto_capture(user_id=user_id, session_id=session_id, text=prompt)

        total_tokens = prompt_tokens + completion_tokens
        cost = _cost(prompt_tokens, completion_tokens)
        logger.log("token", "token usage", session_id=session_id, trace_id=trace.id,
                   data={"prompt_tokens": prompt_tokens, "completion_tokens": completion_tokens,
                         "total": total_tokens, "cost_usd": cost})
        trace.set(tool_calls=tool_calls, reasoning_steps=reasoning,
                  token_usage={"prompt": prompt_tokens, "completion": completion_tokens, "total": total_tokens},
                  cost_usd=cost, model_response=final_text)
        summary = trace.finish(final_text, tokens=total_tokens, cost=cost)

        return AgentResult(
            response=final_text,
            trace_id=trace.id,
            reasoning=reasoning,
            tool_calls=tool_calls,
            retrieved=hits,
            memory=[{"key": r.key, "value": r.value, "scope": r.scope, "source": r.source} for r in mem_records],
            tokens=total_tokens,
            cost_usd=cost,
            latency_ms=summary["latency_ms"],
        )
