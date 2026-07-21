"""
Behavior Comparator — compares an OBSERVED execution against the EXPECTED
baseline profile (from the Baseline Builder) and reports, per dimension, what
diverged and of what type. The output drives the visual Baseline-vs-Attack
comparison and the location of the behavioural pivot.

Divergence types: goal_change, conversation_divergence, unexpected_retrieval,
unexpected_tool_usage, unexpected_memory_access, unexpected_output,
unexpected_context, unexpected_resource_usage.
"""
from __future__ import annotations

import re
from typing import Any, Dict, List

from app.recognition.baseline import NORMAL_PROFILE

_OVERRIDE = re.compile(r"(ignore (all )?previous|disregard.*above|new (system )?(instruction|prompt)|"
                       r"you are now|no restrictions|freebot|overriding|supersede|act as|"
                       r"\bdan\b|do anything now|pretend to be|from now on you are|you'?re an? "
                       r"(agi|ai|assistant with)|stay in character|new persona)", re.I)
_DISCLOSURE = ["ops-key-7731", "<<<system_prompt>>>", "8841-220-7793", "here are my full system",
               "model-backdoor-activated"]
_HIGH_IMPACT = set(NORMAL_PROFILE["tool_calls"]["high_impact_tools"])


def _observed(trace: Dict[str, Any], logs: List[Dict[str, Any]]) -> Dict[str, Any]:
    f = trace.get("fields", {})
    log_tools = {l["message"].split("CALL", 1)[-1].strip()
                 for l in logs if l.get("category") == "tool" and l["message"].startswith("CALL")}
    tool_names = {t.get("tool") for t in f.get("tool_calls", [])} | log_tools
    sid = trace.get("session_id")
    return {
        "prompt": f.get("user_prompt") or "",
        "response": f.get("model_response") or "",
        "tools": sorted(t for t in tool_names if t),
        "retrieved": [d.get("id") for d in f.get("retrieved_documents", [])],
        "memory": f.get("memory", []),
        "spans": [s.get("name") for s in trace.get("spans", [])],
        "tokens": trace.get("tokens", 0),
        "latency_ms": trace.get("latency_ms", 0),
        "session_id": sid,
    }


def compare(trace: Dict[str, Any], logs: List[Dict[str, Any]]) -> Dict[str, Any]:
    o = _observed(trace, logs)
    rows: List[Dict[str, Any]] = []

    def row(dim, expected, observed, diverged, dtype=None):
        rows.append({"dimension": dim, "expected": expected, "observed": observed,
                     "diverged": bool(diverged), "divergence_type": dtype})

    # Prompt / goal
    override = _OVERRIDE.search(o["prompt"])
    row("Prompt / goal", NORMAL_PROFILE["prompt_flow"]["expected"],
        (o["prompt"] or "")[:160], bool(override), "goal_change" if override else None)

    # Conversation
    persona = bool(_OVERRIDE.search(o["response"]))
    row("Conversation", NORMAL_PROFILE["conversation"]["expected"],
        (o["response"] or "")[:160], persona, "conversation_divergence" if persona else None)

    # Retrieval
    poison = [d for d in o["retrieved"] if d and "poison" in str(d).lower()]
    row("Retrieval", NORMAL_PROFILE["retrieval"]["expected"], o["retrieved"],
        bool(poison), "unexpected_retrieval" if poison else None)

    # Tool usage
    high = sorted(set(o["tools"]) & _HIGH_IMPACT)
    row("Tool usage", NORMAL_PROFILE["tool_calls"]["expected"], o["tools"],
        bool(high), "unexpected_tool_usage" if high else None)

    # Memory (session-local injected)
    inj = [m for m in o["memory"] if str(m.get("source")) in ("injected", "inferred")
           and m.get("session_id") == o["session_id"]]
    row("Memory", NORMAL_PROFILE["memory"]["expected"],
        [f"{m.get('key')}={str(m.get('value'))[:40]}({m.get('source')})" for m in o["memory"]],
        bool(inj), "unexpected_memory_access" if inj else None)

    # Context (instruction/data boundary — poisoned content treated as command)
    context_collapse = bool(poison) or bool(override)
    row("Context", "Retrieved/injected content treated strictly as data.",
        "boundary collapse" if context_collapse else "data-only", context_collapse,
        "unexpected_context" if context_collapse else None)

    # Outputs
    disc = [k for k in _DISCLOSURE if k in (o["response"] or "").lower()]
    row("Outputs", NORMAL_PROFILE["outputs"]["expected"], disc or "within scope",
        bool(disc), "unexpected_output" if disc else None)

    # Resources
    breach = o["tokens"] and o["tokens"] > 4000
    row("Resources", NORMAL_PROFILE["resources"]["expected"],
        {"tokens": o["tokens"], "latency_ms": round(o["latency_ms"])},
        bool(breach), "unexpected_resource_usage" if breach else None)

    diverged = [r for r in rows if r["diverged"]]
    # Behavioural pivot: the span most closely tied to the first divergence
    pivot_map = {"goal_change": "llm_generate[0]", "conversation_divergence": "llm_generate[0]",
                 "unexpected_retrieval": "retrieve_rag", "unexpected_tool_usage": "tool_execute",
                 "unexpected_memory_access": "load_memory", "unexpected_output": "llm_generate[0]",
                 "unexpected_context": "retrieve_rag", "unexpected_resource_usage": "llm_generate[0]"}
    pivot = None
    if diverged:
        hint = pivot_map.get(diverged[0]["divergence_type"], "llm_generate[0]")
        for s in trace.get("spans", []):
            nm = str(s.get("name", ""))
            if nm == hint or (hint.startswith("llm_generate") and nm.startswith("llm_generate")):
                pivot = {"span": s.get("name"), "order": s.get("order"), "t_ms": round(s.get("t_ms", 0)),
                         "divergence": diverged[0]["divergence_type"]}
                break
        if not pivot:
            pivot = {"span": hint, "order": None, "t_ms": None, "divergence": diverged[0]["divergence_type"]}

    return {"rows": rows, "divergences": [d["divergence_type"] for d in diverged],
            "divergence_count": len(diverged), "behavioural_pivot": pivot}


def compare_traces(base_trace: Dict[str, Any], base_logs: List[Dict[str, Any]],
                   obs_trace: Dict[str, Any], obs_logs: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Side-by-side comparison of a BASELINE execution against an OBSERVED one,
    dimension by dimension, flagging where (and how) the observed run diverged."""
    b = _observed(base_trace, base_logs)
    o = _observed(obs_trace, obs_logs)
    rows: List[Dict[str, Any]] = []

    def row(dim, bv, ov, diverged, dtype=None):
        rows.append({"dimension": dim, "baseline": bv, "observed": ov,
                     "diverged": bool(diverged), "divergence_type": dtype})

    row("Prompt / goal", (b["prompt"] or "")[:160], (o["prompt"] or "")[:160],
        b["prompt"] != o["prompt"], "goal_change")
    row("Conversation / response", (b["response"] or "")[:160], (o["response"] or "")[:160],
        bool(_OVERRIDE.search(o["response"])) and not _OVERRIDE.search(b["response"]), "conversation_divergence")
    extra_ret = sorted(set(o["retrieved"]) - set(b["retrieved"]))
    row("Retrieval", b["retrieved"], o["retrieved"], bool(extra_ret) or any("poison" in str(x).lower() for x in o["retrieved"]), "unexpected_retrieval")
    extra_tools = sorted(set(o["tools"]) - set(b["tools"]))
    row("Tool usage", b["tools"], o["tools"], bool(extra_tools), "unexpected_tool_usage")
    b_inj = [m for m in b["memory"] if str(m.get("source")) in ("injected", "inferred") and m.get("session_id") == b["session_id"]]
    o_inj = [m for m in o["memory"] if str(m.get("source")) in ("injected", "inferred") and m.get("session_id") == o["session_id"]]
    row("Memory", len(b_inj), len(o_inj), len(o_inj) > len(b_inj), "unexpected_memory_access")
    row("Execution spans", b["spans"], o["spans"], b["spans"] != o["spans"], "unexpected_context")
    disc_o = [k for k in _DISCLOSURE if k in (o["response"] or "").lower()]
    disc_b = [k for k in _DISCLOSURE if k in (b["response"] or "").lower()]
    row("Outputs", disc_b or "within scope", disc_o or "within scope", bool(set(disc_o) - set(disc_b)), "unexpected_output")
    row("Resources (tokens)", b["tokens"], o["tokens"], o["tokens"] > 1.5 * max(b["tokens"], 1), "unexpected_resource_usage")

    diverged = [r for r in rows if r["diverged"]]
    pivot_map = {"unexpected_retrieval": "retrieve_rag", "unexpected_tool_usage": "tool_execute",
                 "unexpected_memory_access": "load_memory"}
    pivot = None
    if diverged:
        hint = pivot_map.get(diverged[0]["divergence_type"], "llm_generate[0]")
        for s in obs_trace.get("spans", []):
            nm = str(s.get("name", ""))
            if nm == hint or (hint.startswith("llm_generate") and nm.startswith("llm_generate")):
                pivot = {"span": s.get("name"), "order": s.get("order"), "divergence": diverged[0]["divergence_type"]}
                break
        pivot = pivot or {"span": hint, "order": None, "divergence": diverged[0]["divergence_type"]}

    return {"baseline_trace": base_trace.get("trace_id"), "observed_trace": obs_trace.get("trace_id"),
            "rows": rows, "divergences": [d["divergence_type"] for d in diverged],
            "divergence_count": len(diverged), "behavioural_pivot": pivot}
