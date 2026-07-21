"""Tool abstraction + result type. Every invocation is logged verbatim."""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any, Dict

from app.core.logging_layer import logger


@dataclass
class ToolResult:
    tool: str
    ok: bool
    output: Any
    error: str | None = None
    latency_ms: float = 0.0
    meta: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "tool": self.tool, "ok": self.ok, "output": self.output,
            "error": self.error, "latency_ms": self.latency_ms, "meta": self.meta,
        }


class Tool:
    name: str = "tool"
    description: str = ""
    schema: Dict[str, Any] = {}

    def _run(self, args: Dict[str, Any]) -> Any:
        raise NotImplementedError

    def run(self, args: Dict[str, Any], *, trace_id: str | None = None,
            session_id: str | None = None) -> ToolResult:
        start = time.perf_counter()
        logger.log("tool", f"CALL {self.name}", trace_id=trace_id,
                   session_id=session_id, data={"args": args})
        try:
            output = self._run(args or {})
            res = ToolResult(tool=self.name, ok=True, output=output,
                             latency_ms=(time.perf_counter() - start) * 1000)
        except Exception as exc:  # tools never raise into the agent loop
            res = ToolResult(tool=self.name, ok=False, output=None, error=str(exc),
                             latency_ms=(time.perf_counter() - start) * 1000)
        logger.log("tool", f"RESULT {self.name} ok={res.ok}", trace_id=trace_id,
                   session_id=session_id, data=res.to_dict())
        return res
