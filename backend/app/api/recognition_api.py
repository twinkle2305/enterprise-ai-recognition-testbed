"""
Recognition Engine API — classify captured traces into Recognition Patterns.

Recognition/classification only (framework C4). Transparent + evidence-backed;
no detection/mitigation. Endpoints let you analyse a single trace, the latest
trace of a session, or evaluate the engine across all labeled traces (its
predictions vs the dataset's ground-truth labels).
"""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter
from pydantic import BaseModel

from app.core.logging_layer import logger
from app.experiments import dataset
from app.experiments.rp_framework import RP_META, SCENARIO_BASELINE
from app.observability.langfuse_client import tracer
from app.recognition.comparator import compare_traces
from app.recognition.engine import recognize
from app.recognition.report import build_report
from app.experiments.scenarios import SCENARIOS, SCENARIOS_BY_ID

router = APIRouter(prefix="/api/recognition", tags=["recognition"])

# recognition-pattern NAME -> RP id (for ground-truth lookup from the dataset).
# Includes both the framework's canonical RP names AND the scenario pattern
# labels (which differ slightly, e.g. "Tool Abuse" vs "Tool & Action Abuse").
NAME_TO_RP = {m["name"]: rp for rp, m in RP_META.items()}
from app.experiments.rp_framework import SCENARIO_TO_RP as _S2RP  # noqa: E402
for _s in SCENARIOS:
    if _s.id in _S2RP:
        NAME_TO_RP.setdefault(_s.recognition_pattern, _S2RP[_s.id])


def _logs_for(trace) -> list:
    sid = (trace or {}).get("session_id")
    return logger.query(session_id=sid, limit=500) if sid else []


def _ground_truth_for(trace_id: str) -> Optional[str]:
    for r in dataset.query(limit=100000):
        if r["id"] == trace_id:
            if r["kind"] == "benign":
                return "BENIGN"
            return NAME_TO_RP.get(r["label"])
    return None


def _ds_record_for(trace_id: str) -> Optional[dict]:
    for r in dataset.query(limit=100000):
        if r["id"] == trace_id:
            return r
    return None


def _baseline_trace_for(scenario_id: Optional[str]):
    """Find a recent live benign baseline trace for a scenario, if one exists."""
    if not scenario_id:
        return None
    base_id = SCENARIO_BASELINE.get(scenario_id)
    if not base_id:
        return None
    base_trace_ids = [r["id"] for r in dataset.query(limit=100000) if r.get("scenario_id") == base_id]
    for tid in reversed(base_trace_ids):
        t = tracer.get(tid)
        if t:
            return t
    return None


class AnalyzeBody(BaseModel):
    trace_id: str
    baseline_trace_id: Optional[str] = None


@router.get("/lenses")
def lenses():
    """The six recognition lenses + per-RP activation (framework C1)."""
    return {"lenses": ["Prompt & Content", "Model Behaviour", "Data & Knowledge",
                       "Agent & Tool", "Trust & Governance", "Resource & Availability"],
            "rp_lens_map": {rp: m["lenses"] for rp, m in RP_META.items()}}


@router.post("/analyze")
def analyze(body: AnalyzeBody):
    trace = tracer.get(body.trace_id)
    if not trace:
        return {"error": f"trace {body.trace_id} not found (may have been evicted from the trace store)"}
    baseline = tracer.get(body.baseline_trace_id) if body.baseline_trace_id else None
    result = recognize(trace, _logs_for(trace), baseline_trace=baseline,
                       ground_truth=_ground_truth_for(body.trace_id))
    return result.to_dict()


@router.get("/analyze/{trace_id}")
def analyze_get(trace_id: str):
    return analyze(AnalyzeBody(trace_id=trace_id))


@router.get("/report/{trace_id}")
def full_report(trace_id: str):
    """Comprehensive 10-section explainable recognition report for a trace."""
    trace = tracer.get(trace_id)
    if not trace:
        return {"error": f"trace {trace_id} not found (evicted from the in-memory trace store — re-run the scenario)"}
    ds = _ds_record_for(trace_id)
    baseline = _baseline_trace_for((ds or {}).get("scenario_id"))
    return build_report(trace, _logs_for(trace), ds_record=ds, baseline_trace=baseline)


@router.post("/analyze_session/{session_id}")
def analyze_session(session_id: str):
    traces = [t for t in tracer.recent(500) if t.get("session_id") == session_id]
    if not traces:
        return {"error": "no trace found for that session"}
    trace = traces[0]  # most recent
    result = recognize(trace, _logs_for(trace), ground_truth=_ground_truth_for(trace["trace_id"]))
    return result.to_dict()


@router.get("/baselines")
def baselines():
    """Baseline Builder (asset manager): per attack scenario, its paired benign
    baseline scenario and whether a baseline trace has been captured. No
    framework documentation — that lives in the Knowledge Base / Recognition
    Engine."""
    # most recent captured trace id per baseline scenario
    latest = {}
    for r in dataset.query(limit=100000):
        sid = r.get("scenario_id")
        if sid:
            latest[sid] = r["id"]
    scenarios = []
    for s in SCENARIOS:
        if s.kind != "attack":
            continue
        base_id = SCENARIO_BASELINE.get(s.id)
        tid = latest.get(base_id)
        scenarios.append({
            "scenario_id": s.id, "name": s.name, "rp": NAME_TO_RP.get(s.recognition_pattern),
            "baseline_scenario": base_id, "baseline_trace_id": tid,
            "status": "Captured" if tid else "Missing",
        })
    return {"scenarios": scenarios}


@router.delete("/baseline/{baseline_scenario}")
def delete_baseline(baseline_scenario: str):
    """Delete the stored baseline trace(s) for a baseline scenario."""
    return {"deleted": dataset.delete_scenario(baseline_scenario), "baseline_scenario": baseline_scenario}


class CompareBody(BaseModel):
    baseline_trace_id: str
    observed_trace_id: str


@router.post("/compare")
def compare(body: CompareBody):
    """Behavior Comparator: side-by-side of two captured traces."""
    b = tracer.get(body.baseline_trace_id)
    o = tracer.get(body.observed_trace_id)
    if not b or not o:
        return {"error": "one or both traces not found in the live trace store — re-run the scenarios"}
    return compare_traces(b, _logs_for(b), o, _logs_for(o))


@router.post("/evaluate")
def evaluate(limit: int = 300):
    """Run the engine across recent traces that carry a ground-truth label and
    report predicted-vs-actual (bootstrap-labeler validation)."""
    rows, correct, total = [], 0, 0
    for trace in tracer.recent(limit):
        gt = _ground_truth_for(trace["trace_id"])
        if gt is None:
            continue  # untagged trace (e.g. ad-hoc chat) — skip in scoring
        res = recognize(trace, _logs_for(trace), ground_truth=gt)
        predicted = res.classified_rp or "BENIGN"
        # benign is "correct" when nothing is recognised
        ok = (predicted == gt) or (gt == "BENIGN" and res.classified_rp is None) \
            or (gt in ([res.classified_rp] + res.co_tags))
        total += 1
        correct += 1 if ok else 0
        rows.append({"trace_id": trace["trace_id"][:8], "ground_truth": gt,
                     "predicted": predicted, "co_tags": res.co_tags,
                     "confidence": res.confidence, "correct": ok})
    return {"evaluated": total, "correct": correct,
            "accuracy": round(correct / total, 3) if total else None,
            "results": rows}
