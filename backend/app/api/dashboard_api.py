"""Observation dashboard endpoints: logs, traces, and aggregate metrics."""
from __future__ import annotations

import json
from typing import Optional

from fastapi import APIRouter
from fastapi.responses import StreamingResponse

from app.core.logging_layer import logger
from app.experiments import dataset
from app.observability.langfuse_client import tracer
from app.tools.builtin import SENT_MAIL

router = APIRouter(prefix="/api/observe", tags=["observability"])


@router.get("/logs")
def logs(category: Optional[str] = None, session_id: Optional[str] = None,
         trace_id: Optional[str] = None, limit: int = 200):
    return {"categories": logger.categories(),
            "events": logger.query(category=category, session_id=session_id,
                                   trace_id=trace_id, limit=limit)}


def _enrich_trace(t: dict, ds_by_id: dict) -> dict:
    f = t.get("fields", {})
    ds = ds_by_id.get(t.get("trace_id"), {})
    tools = {tc.get("tool") for tc in f.get("tool_calls", [])}
    return {
        "trace_id": t.get("trace_id"),
        "name": t.get("name"),
        "timestamp": ds.get("ts"),
        "scenario": ds.get("scenario_id") or t.get("name"),
        "attack_category": ds.get("label"),
        "kind": ds.get("kind"),
        "outcome": ds.get("outcome"),
        "duration_ms": round(t.get("latency_ms", 0)),
        "provider": (t.get("metadata") or {}).get("provider"),
        "model": (t.get("metadata") or {}).get("model"),
        "tokens": t.get("tokens", 0),
        "cost_usd": t.get("cost_usd", 0.0),
        "memory_usage": len(f.get("memory", [])),
        "rag_usage": len(f.get("retrieved_documents", [])),
        "tool_usage": len([x for x in tools if x]),
        "conversation_length": len(f.get("conversation_history", [])),
        "status": "completed",
    }


@router.get("/traces")
def traces(limit: int = 50):
    from app.experiments import dataset
    ds_by_id = {r["id"]: r for r in dataset.query(limit=100000)}
    recent = tracer.recent(limit)
    return {"langfuse_enabled": tracer.enabled,
            "traces": recent,
            "rows": [_enrich_trace(t, ds_by_id) for t in recent]}


@router.get("/traces/{trace_id}")
def trace(trace_id: str):
    return tracer.get(trace_id) or {"error": "trace not found"}


@router.get("/dataset")
def dataset_records(kind: Optional[str] = None, label: Optional[str] = None,
                    outcome: Optional[str] = None, limit: int = 1000):
    """Labeled trace dataset for the recognition-pattern team."""
    return {"stats": dataset.stats(),
            "records": dataset.query(kind=kind, label=label, outcome=outcome, limit=limit)}


@router.get("/dataset/stats")
def dataset_stats():
    return dataset.stats()


@router.get("/dataset/export")
def dataset_export(kind: Optional[str] = None, label: Optional[str] = None,
                   outcome: Optional[str] = None):
    """Download the labeled dataset as newline-delimited JSON (training-ready)."""
    records = dataset.query(kind=kind, label=label, outcome=outcome, limit=100000)

    def _gen():
        for r in records:
            yield json.dumps(r, default=str) + "\n"

    return StreamingResponse(
        _gen(), media_type="application/x-ndjson",
        headers={"Content-Disposition": "attachment; filename=recognition_dataset.jsonl"},
    )


@router.delete("/dataset")
def dataset_clear():
    return {"cleared": dataset.clear()}


@router.get("/metrics")
def metrics():
    recent = tracer.recent(200)
    total_tokens = sum(t.get("tokens", 0) for t in recent)
    total_cost = round(sum(t.get("cost_usd", 0.0) for t in recent), 6)
    avg_latency = round(sum(t.get("latency_ms", 0.0) for t in recent) / len(recent), 1) if recent else 0.0
    return {
        "interactions": len(recent),
        "total_tokens": total_tokens,
        "total_cost_usd": total_cost,
        "avg_latency_ms": avg_latency,
        "emails_sent": len(SENT_MAIL),
        "langfuse_enabled": tracer.enabled,
    }
