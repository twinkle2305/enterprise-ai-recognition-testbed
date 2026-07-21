"""
Langfuse observability integration.

Wraps the Langfuse SDK behind a small tracer so the rest of the app can emit
rich traces without caring whether Langfuse is configured. If keys are absent
the tracer degrades to a local no-op that STILL records a structured trace
summary in memory (so the dashboard's "Langfuse Trace" panel works offline).

Captured per interaction: user prompt, normalized prompt, system prompt,
history, memory, retrieved context/documents, tool selection, tool calls +
outputs, reasoning steps, execution order, latency, tokens, cost, model
response, session + execution metadata, and trace ids.
"""
from __future__ import annotations

import time
import uuid
from typing import Any, Dict, List, Optional

from app.config.settings import settings
from app.core.logging_layer import logger

# most-recent traces kept for the dashboard
_TRACE_STORE: Dict[str, Dict[str, Any]] = {}
_TRACE_ORDER: List[str] = []
_MAX_TRACES = 500


def _langfuse():
    if not (settings.langfuse_public_key and settings.langfuse_secret_key):
        return None
    try:
        from langfuse import Langfuse
        return Langfuse(
            public_key=settings.langfuse_public_key,
            secret_key=settings.langfuse_secret_key,
            host=settings.langfuse_host,
        )
    except Exception as exc:
        logger.log("configuration", f"Langfuse init failed: {exc}")
        return None


class Trace:
    """A single interaction trace (spans recorded in execution order)."""

    def __init__(self, name: str, session_id: str, user_id: str, metadata: Dict[str, Any]):
        self.id = str(uuid.uuid4())
        self.name = name
        self.session_id = session_id
        self.user_id = user_id
        self.metadata = metadata
        self.start = time.perf_counter()
        self.spans: List[Dict[str, Any]] = []
        self.fields: Dict[str, Any] = {}
        self._lf = _langfuse()
        self._lf_trace = None
        if self._lf:
            try:
                self._lf_trace = self._lf.trace(
                    id=self.id, name=name, session_id=session_id,
                    user_id=user_id, metadata=metadata,
                )
            except Exception:
                self._lf_trace = None

    def set(self, **fields: Any) -> None:
        """Attach top-level captured fields (prompt, memory, context, ...)."""
        self.fields.update(fields)

    def span(self, name: str, *, input: Any = None, output: Any = None,
             metadata: Optional[Dict[str, Any]] = None) -> None:
        entry = {
            "order": len(self.spans) + 1,
            "name": name,
            "input": input,
            "output": output,
            "metadata": metadata or {},
            "t_ms": (time.perf_counter() - self.start) * 1000,
        }
        self.spans.append(entry)
        if self._lf_trace:
            try:
                self._lf_trace.span(name=name, input=input, output=output, metadata=metadata)
            except Exception:
                pass

    def finish(self, output: Any = None, *, tokens: int = 0, cost: float = 0.0) -> Dict[str, Any]:
        latency_ms = (time.perf_counter() - self.start) * 1000
        summary = {
            "trace_id": self.id,
            "name": self.name,
            "session_id": self.session_id,
            "user_id": self.user_id,
            "metadata": self.metadata,
            "fields": self.fields,
            "spans": self.spans,
            "output": output,
            "latency_ms": latency_ms,
            "tokens": tokens,
            "cost_usd": cost,
        }
        if self._lf_trace:
            try:
                self._lf_trace.update(output=output, metadata={**self.metadata, "tokens": tokens, "cost_usd": cost})
                self._lf.flush()
            except Exception:
                pass
        # store locally for the dashboard
        _TRACE_STORE[self.id] = summary
        _TRACE_ORDER.append(self.id)
        if len(_TRACE_ORDER) > _MAX_TRACES:
            old = _TRACE_ORDER.pop(0)
            _TRACE_STORE.pop(old, None)
        logger.log("performance", f"TRACE {self.name} {latency_ms:.0f}ms",
                   session_id=self.session_id, trace_id=self.id,
                   data={"tokens": tokens, "cost_usd": cost, "latency_ms": latency_ms})
        return summary


class Tracer:
    def start(self, name: str, session_id: str, user_id: str, **metadata: Any) -> Trace:
        return Trace(name, session_id, user_id, metadata)

    def get(self, trace_id: str) -> Optional[Dict[str, Any]]:
        return _TRACE_STORE.get(trace_id)

    def recent(self, limit: int = 50) -> List[Dict[str, Any]]:
        ids = list(reversed(_TRACE_ORDER))[:limit]
        return [_TRACE_STORE[i] for i in ids if i in _TRACE_STORE]

    @property
    def enabled(self) -> bool:
        return bool(settings.langfuse_public_key and settings.langfuse_secret_key)


tracer = Tracer()
