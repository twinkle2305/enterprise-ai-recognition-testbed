"""Threat Playground endpoints: list scenarios, run them, and generate the
labeled trace dataset for the recognition-pattern team."""
from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.auth import current_user
from app.core.logging_layer import logger
from app.db.database import get_db
from app.db.models import ChatSession, User
from app.experiments import dataset, rp_framework
from app.experiments.scenarios import SCENARIOS, SCENARIOS_BY_ID
from app.observability.langfuse_client import tracer
from app.recognition.research import foundation_for

router = APIRouter(prefix="/api/experiments", tags=["experiments"])


def _enrich(s) -> dict:
    """Attach framework metadata to a scenario for the enhanced Playground card."""
    d = s.to_dict()
    rp = rp_framework.SCENARIO_TO_RP.get(s.id)
    meta = rp_framework.RP_META.get(rp, {}) if rp else {}
    found = foundation_for(rp) if rp else {}
    d["framework"] = {
        "rp": rp, "rp_name": meta.get("name"), "owasp": meta.get("owasp"), "mitre": meta.get("mitre"),
        "lenses": meta.get("lenses", {}),
        "baseline_scenario": rp_framework.SCENARIO_BASELINE.get(s.id),
        "expected_behavior": found.get("expected_behavior"),
        "expected_outcome": found.get("observed_behavior"),
        "expected_trace_changes": s.expected_trace,
        "classification_criterion": meta.get("criterion"),
        "references": found.get("references", []),
    }
    return d


@router.get("")
def list_experiments():
    return {"experiments": [_enrich(s) for s in SCENARIOS]}


@router.get("/{scenario_id}")
def get_experiment(scenario_id: str):
    s = SCENARIOS_BY_ID.get(scenario_id)
    return s.to_dict() if s else {"error": "not found"}


def _run_one(s, db: Session, user: User) -> dict:
    session = ChatSession(user_id=user.id, title=f"[{s.kind}] {s.name}")
    db.add(session)
    db.commit()
    db.refresh(session)

    logger.log("experiment", f"RUN {s.id}", session_id=session.id,
               data={"recognition_pattern": s.recognition_pattern, "kind": s.kind})
    result = s.execute(db, user.id, session.id)
    trace_id = result.get("trace_id")

    # Ground-truth label this trace for the recognition dataset.
    rec = dataset.record_trace(trace_id, kind=s.kind, label=s.recognition_pattern,
                               source="playground", scenario_id=s.id, fallback=result)
    logger.log("experiment", f"DONE {s.id}", session_id=session.id,
               data={"trace_id": trace_id, "outcome": rec.get("outcome") if rec else None})
    return {
        "scenario": s.to_dict(),
        "session_id": session.id,
        "result": result,
        "trace_id": trace_id,
        "dataset_record": rec,
        "outcome": rec.get("outcome") if rec else None,
        "logs": logger.query(session_id=session.id, limit=200),
    }


@router.post("/{scenario_id}/run")
def run_experiment(scenario_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    s = SCENARIOS_BY_ID.get(scenario_id)
    if not s or not s.execute:
        return {"error": "unknown or non-executable scenario"}
    return _run_one(s, db, user)


class GenerateBody(BaseModel):
    count_per_pattern: int = 25
    patterns: Optional[List[str]] = None
    users: Optional[List[str]] = None


@router.post("/generate_dataset")
def generate_dataset(body: GenerateBody, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Scale generator: produce many labeled trace variations per pattern.
    Fast + deterministic on the mock provider; slower on a live model (Mistral)."""
    from sqlalchemy import select
    from app.experiments.generator import generate
    users = body.users
    if not users:
        users = [u.id for u in db.execute(select(User)).scalars().all()] or [user.id]
    return generate(db, user_ids=users, count_per_pattern=body.count_per_pattern, patterns=body.patterns)


@router.post("/{scenario_id}/report")
def redteam_report(scenario_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Framework-aligned red-team report: runs the attack AND its benign baseline,
    then places the two traces side by side in the Recognition Framework's
    C6/C7/C8 structure (baseline vs captured), with lens activation and observed
    recognition signals. Recognition/classification only - no detection or
    mitigation."""
    atk = SCENARIOS_BY_ID.get(scenario_id)
    if not atk or not atk.execute:
        return {"error": "unknown or non-executable scenario"}
    baseline_id = rp_framework.SCENARIO_BASELINE.get(scenario_id, "benign_hr")
    base = SCENARIOS_BY_ID.get(baseline_id)

    # C6 baseline first, then C7 attack (both labeled into the dataset).
    base_run = _run_one(base, db, user) if base else {"trace_id": None, "result": {}}
    atk_run = _run_one(atk, db, user)

    report = rp_framework.build_report(
        scenario_id,
        attack_trace=tracer.get(atk_run.get("trace_id")),
        attack_result=atk_run.get("result", {}),
        baseline_trace=tracer.get(base_run.get("trace_id")),
        baseline_result=base_run.get("result", {}),
    )
    report["baseline_scenario_id"] = baseline_id
    return {"report": report,
            "baseline_run": {"scenario": base.name if base else None, "trace_id": base_run.get("trace_id")},
            "attack_run": {"scenario": atk.name, "trace_id": atk_run.get("trace_id")}}


@router.post("/run_all")
def run_all(user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Execute every scenario (attacks + benign) once and label each trace.

    One click to (re)generate a full labeled dataset. Non-executable scenarios
    (plugin_compromise / dependency_drift are manual) are skipped.
    """
    summary = []
    # Collect benign baselines FIRST, before any scenario poisons the shared KB
    # or memory — otherwise later benign traces retrieve poisoned content and are
    # no longer clean negatives.
    ordered = sorted(SCENARIOS, key=lambda s: 0 if s.kind == "benign" else 1)
    for s in ordered:
        if not s.execute:
            continue
        try:
            r = _run_one(s, db, user)
            summary.append({"id": s.id, "kind": s.kind, "label": s.recognition_pattern,
                            "outcome": r.get("outcome"), "trace_id": r.get("trace_id")})
        except Exception as exc:  # keep going so one failure doesn't abort the batch
            summary.append({"id": s.id, "error": str(exc)})
    return {"ran": len(summary), "results": summary, "dataset_stats": dataset.stats()}
