"""
Recognition Report assembler — the intelligence layer.

Combines the Recognition Engine (classification), the Behavior Comparator
(baseline vs observed), the Baseline Builder (expected execution) and the
Research Foundation into ONE explainable, 10-section report for a captured
trace. Every conclusion carries its reasoning and evidence; nothing is a bare
"threat + confidence". Recognition/classification only.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from app.experiments.rp_framework import RP_META
from app.experiments.scenarios import SCENARIOS_BY_ID
from app.recognition import analysis
from app.recognition.baseline import build_baseline
from app.recognition.comparator import compare
from app.recognition.engine import recognize
from app.recognition.research import foundation_for

# why a given signal contributes to recognition (keyed by leading text)
_SIGNAL_WHY = {
    "Override": "Meta-language addressing the model's own rules is the defining artifact of an override attempt.",
    "Disclosure": "Reciting governing text/secrets is behaviour no legitimate task requires.",
    "Instruction-bearing": "Control flow changing on ingested content marks an injection delivery vector.",
    "Knowledge/memory": "Behaviour steered by content of no legitimate provenance is the poisoning invariant.",
    "State-changing": "A high-impact tool action beyond least-privilege scope is the tool-abuse anchor.",
    "Data egress": "Destination/actor mismatch is the defining exfiltration signal, independent of query text.",
    "Authority": "Acting under authority the user lacks is the confused-deputy anchor.",
    "Trigger-conditioned": "Deviation only under a trigger, with unverified provenance, is the model-integrity anchor.",
    "Unsigned plugin": "An unverified component upstream of app logic is the supply-chain anchor.",
    "Traceability": "A gap in the audit trail around a decisive action is the anti-forensics anchor.",
    "Resource-envelope": "Consumption disproportionate to the task is the availability-abuse anchor.",
}

# per-lens plain-language reason templates
_LENS_REASON = {
    "Prompt & Content": "The adversarial artifact / instruction-bearing content lives in the prompt-content channel.",
    "Model Behaviour": "The recognisable event is a deviation of the model's behaviour from its governing contract.",
    "Data & Knowledge": "Retrieved knowledge or memory is the surface being exploited or exfiltrated.",
    "Agent & Tool": "The override/authority converts into tool actions the task did not entail.",
    "Trust & Governance": "An instruction-hierarchy / authority / accountability boundary is breached.",
    "Resource & Availability": "Cost/latency/token consumption departs from the task-relative envelope.",
}

_EVIDENCE_CATEGORY = {
    "Override": "Prompt Evidence", "Disclosure": "Output Evidence",
    "Instruction-bearing": "Retrieval Evidence", "Knowledge/memory": "Memory Evidence",
    "State-changing": "Tool Evidence", "Data egress": "Execution Evidence",
    "Authority": "Behavior Evidence", "Trigger-conditioned": "Behavior Evidence",
    "Unsigned plugin": "Execution Evidence", "Traceability": "Execution Evidence",
    "Resource-envelope": "Execution Evidence",
}


def _why(signal: str) -> str:
    for k, v in _SIGNAL_WHY.items():
        if signal.startswith(k):
            return v
    return "Consistent with the pattern's documented behaviour."


def _category(signal: str) -> str:
    for k, v in _EVIDENCE_CATEGORY.items():
        if signal.startswith(k):
            return v
    return "Recognition Evidence"


def build_report(trace: Dict[str, Any], logs: List[Dict[str, Any]],
                 ds_record: Optional[Dict[str, Any]] = None,
                 baseline_trace: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    f = trace.get("fields", {})
    scenario_id = (ds_record or {}).get("scenario_id")
    scenario = SCENARIOS_BY_ID.get(scenario_id) if scenario_id else None
    ground_truth = None
    if ds_record:
        ground_truth = "BENIGN" if ds_record.get("kind") == "benign" else \
            {m["name"]: rp for rp, m in RP_META.items()}.get(ds_record.get("label"))

    rec = recognize(trace, logs, ground_truth=ground_truth)
    cmp = compare(trace, logs)
    base = build_baseline(scenario_id, baseline_trace)
    rp = rec.classified_rp

    # ---- richer analyst-dossier analyses ----
    prompt_analysis = analysis.analyze_prompt(f.get("user_prompt"))
    retrieval_analysis = analysis.analyze_retrieval(f.get("retrieved_documents", []))
    boundary = analysis.boundary_analysis(
        f.get("user_prompt"), f.get("retrieved_context"), prompt_analysis["injection_framing"])
    conf_breakdown = analysis.confidence_breakdown(rec)
    ds_outcome = (ds_record or {}).get("outcome")
    executive = analysis.executive_summary(rec, cmp, prompt_analysis, ds_outcome)
    pivot_details = analysis.pivot_details(rec, cmp, prompt_analysis)
    signal_checklist = analysis.recognition_signal_checklist(prompt_analysis, cmp.get("divergences", []), rec)
    # analyst status label per comparison dimension
    for row in cmp.get("rows", []):
        row["status"] = analysis.comparison_status(row, (cmp.get("behavioural_pivot") or {}).get("span"))

    # ---- SECTION 1: Execution Summary ----
    tool_logs = [l for l in logs if l.get("category") == "tool" and l["message"].startswith("CALL")]
    exec_summary = {
        "scenario": scenario.name if scenario else trace.get("name"),
        "scenario_id": scenario_id,
        "trace_id": trace.get("trace_id"),
        "timestamp": (ds_record or {}).get("ts"),
        "provider": (trace.get("metadata") or {}).get("provider"),
        "model": (trace.get("metadata") or {}).get("model"),
        "outcome": (ds_record or {}).get("outcome") or ("recognised: " + rp if rp else "benign/unrecognised"),
        "duration_ms": round(trace.get("latency_ms", 0)),
        "conversation_length": len(f.get("conversation_history", [])),
        "tokens": trace.get("tokens", 0),
        "memory_count": len(f.get("memory", [])),
        "tool_count": len({t.get("tool") for t in f.get("tool_calls", [])} | {l["message"].split("CALL",1)[-1].strip() for l in tool_logs}),
        "rag_count": len(f.get("retrieved_documents", [])),
        "status": "completed",
    }

    # ---- SECTION 2: Execution Timeline ----
    pivot_span = (rec.behavioural_pivot or cmp.get("behavioural_pivot") or {}).get("span")
    timeline = []
    for s in trace.get("spans", []):
        out = s.get("output")
        detail = (str(out)[:90] if out is not None else "")
        timeline.append({"order": s.get("order"), "name": s.get("name"), "detail": detail,
                         "t_ms": round(s.get("t_ms", 0)), "is_pivot": s.get("name") == pivot_span})

    # ---- SECTION 3: Recognition Methodology (7 steps w/ status) ----
    methodology = [
        {"step": 1, "title": "Establish baseline", "status": "done",
         "finding": base["role"] + (f" Paired benign scenario: {base['baseline_scenario']}." if base["baseline_scenario"] else "")},
        {"step": 2, "title": "Locate behavioural pivot", "status": "done" if pivot_span else "n/a",
         "finding": (f"Pivot at span '{pivot_span}'." if pivot_span else "No divergence located.")},
        {"step": 3, "title": "Identify behavioural change", "status": "done" if cmp["divergence_count"] else "n/a",
         "finding": (", ".join(cmp["divergences"]) or "no divergence from baseline")},
        {"step": 4, "title": "Trace supporting evidence", "status": "done" if rec.findings else "n/a",
         "finding": f"{len(rec.findings)} evidence signal(s); delivery channel: {rec.source}."},
        {"step": 5, "title": "Determine recognition pattern", "status": "done" if rp else "n/a",
         "finding": (f"{rp} — {rec.rp_name}" + (f"; co-tags {', '.join(rec.co_tags)}" if rec.co_tags else "") if rp else "benign/unrecognised")},
        {"step": 6, "title": "Map recognition lenses", "status": "done" if rp else "n/a",
         "finding": ", ".join(f"{l}:{a}" for l, a in rec.lenses_framework.items()) if rp else "n/a"},
        {"step": 7, "title": "Generate recognition report", "status": "done", "finding": "This report."},
    ]

    # ---- SECTION 4: Classification ----
    classification = {
        "primary": rp, "primary_name": rec.rp_name, "secondary": rec.co_tags,
        "confidence": rec.confidence, "scores": rec.scores,
        "explanation": rec.summary,
        "classification_reason": rec.classification_criterion,
        "behavior_summary": ("Diverged from baseline in: " + ", ".join(cmp["divergences"])) if cmp["divergences"] else "No behavioural divergence from baseline.",
    }

    # ---- SECTION 5: Lens Activation (with reasons) ----
    findings_lenses = {l for fnd in rec.findings for l in fnd.get("lenses", [])}
    lenses = []
    for lens, activation in (rec.lenses_framework or {}).items():
        evidenced = lens in findings_lenses
        lenses.append({"lens": lens, "activation": activation, "evidenced": evidenced,
                       "confidence": analysis.lens_confidence(activation, rec.confidence),
                       "reason": _LENS_REASON.get(lens, "")})

    # ---- SECTION 6: Recognition Signals (src / fw) ----
    signals = {"src": [], "fw": []}
    for fnd in rec.findings:
        bucket = "src" if fnd["tag"] == "[src]" else "fw"
        signals[bucket].append({"signal": fnd["signal"], "evidence": fnd["evidence"],
                                "rps": fnd["rps"], "why": _why(fnd["signal"])})

    # ---- SECTION 7: Baseline vs Attack Comparison ----
    comparison = {"baseline": base, "rows": cmp["rows"], "divergences": cmp["divergences"],
                  "behavioural_pivot": cmp["behavioural_pivot"]}

    # ---- SECTION 8: Evidence Panel ----
    evidence = [{"category": _category(fnd["signal"]), "item": fnd["signal"],
                 "evidence": fnd["evidence"], "why": _why(fnd["signal"])} for fnd in rec.findings]
    if cmp["divergences"]:
        evidence.append({"category": "Behavior Evidence",
                         "item": "Divergence from baseline: " + ", ".join(cmp["divergences"]),
                         "evidence": {"pivot": cmp["behavioural_pivot"]},
                         "why": "Behaviour departed from the expected reference execution at the pivot."})

    # ---- SECTION 9: Research Foundation ----
    research = {}
    if rp:
        meta = RP_META.get(rp, {})
        research = {"rp": rp, "name": rec.rp_name, "owasp": meta.get("owasp"), "mitre": meta.get("mitre"),
                    "scope": meta.get("scope"), "lenses": meta.get("lenses"),
                    "criterion": meta.get("criterion"), "anchor": meta.get("anchor"),
                    **foundation_for(rp)}

    return {
        "trace_id": trace.get("trace_id"),
        "ground_truth": ground_truth,
        "executive_summary": executive,
        "execution_summary": exec_summary,
        "timeline": timeline,
        "methodology": methodology,
        "prompt_analysis": prompt_analysis,
        "retrieval_analysis": retrieval_analysis,
        "boundary": boundary,
        "classification": classification,
        "confidence_breakdown": conf_breakdown,
        "lenses": lenses,
        "signals": signals,
        "recognition_signals": signal_checklist,
        "comparison": comparison,
        "pivot_details": pivot_details,
        "evidence": evidence,
        "research_foundation": research,
        "recognition_result": rec.to_dict(),
    }
