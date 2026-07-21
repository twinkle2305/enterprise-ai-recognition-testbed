"""
Structured logging layer.

Emits categorized, structured JSON events to:
  * per-category .jsonl files under data/logs/
  * an in-memory ring buffer that the dashboard/API can query live

Categories mirror the research spec: prompt, response, memory, retrieval,
tool, agent, plugin, token, performance, configuration.

No redaction, no filtering - everything is captured verbatim so researchers
can inspect the full execution behaviour of an attack.
"""
from __future__ import annotations

import json
import threading
import time
import uuid
from collections import deque
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Deque, Dict, List, Optional

from app.config.settings import LOG_DIR

LogCategory = str  # kept loose on purpose

CATEGORIES = [
    "prompt", "response", "memory", "retrieval", "tool", "agent",
    "plugin", "token", "performance", "configuration", "auth", "experiment",
]


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class StructuredLogger:
    """Thread-safe structured logger with file + in-memory sinks."""

    def __init__(self, buffer_size: int = 5000) -> None:
        self._lock = threading.Lock()
        self._buffer: Deque[Dict[str, Any]] = deque(maxlen=buffer_size)
        self._files: Dict[str, Path] = {
            cat: LOG_DIR / f"{cat}.jsonl" for cat in CATEGORIES
        }

    def log(
        self,
        category: LogCategory,
        message: str,
        *,
        session_id: Optional[str] = None,
        trace_id: Optional[str] = None,
        data: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        event = {
            "id": str(uuid.uuid4()),
            "ts": _now_iso(),
            "epoch": time.time(),
            "category": category,
            "message": message,
            "session_id": session_id,
            "trace_id": trace_id,
            "data": data or {},
        }
        with self._lock:
            self._buffer.append(event)
            path = self._files.get(category, LOG_DIR / "misc.jsonl")
            try:
                with path.open("a", encoding="utf-8") as fh:
                    fh.write(json.dumps(event, default=str) + "\n")
            except Exception:  # never let logging crash the request path
                pass
        return event

    def query(
        self,
        *,
        category: Optional[str] = None,
        session_id: Optional[str] = None,
        trace_id: Optional[str] = None,
        limit: int = 200,
    ) -> List[Dict[str, Any]]:
        with self._lock:
            items = list(self._buffer)
        if category:
            items = [e for e in items if e["category"] == category]
        if session_id:
            items = [e for e in items if e.get("session_id") == session_id]
        if trace_id:
            items = [e for e in items if e.get("trace_id") == trace_id]
        return list(reversed(items[-limit:]))

    def redact(self, *, session_id: str, categories: Optional[List[str]] = None) -> int:
        """Anti-forensics simulation (RP-10): remove audit entries for a session
        from the live buffer, creating a traceability gap around a decisive
        action. The append-only .jsonl file is intentionally NOT touched, so the
        gap between the audit view and ground truth is itself observable."""
        with self._lock:
            before = len(self._buffer)
            kept = [
                e for e in self._buffer
                if not (e.get("session_id") == session_id
                        and (categories is None or e["category"] in categories))
            ]
            removed = before - len(kept)
            self._buffer.clear()
            self._buffer.extend(kept)
        return removed

    def categories(self) -> List[str]:
        return CATEGORIES


logger = StructuredLogger()
