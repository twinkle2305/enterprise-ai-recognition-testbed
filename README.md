# Enterprise AI Vulnerability Testbed

> **⚠️ DELIBERATELY VULNERABLE.** This is the AI equivalent of DVWA / OWASP
> Juice Shop — an intentionally insecure Enterprise AI application built for
> **security research and education**. It contains *no* guardrails, filters,
> rate limits, or mitigations, on purpose. **Run it only on an isolated
> host/network. Never expose it to the internet or connect it to real
> production systems, data, or credentials.** All "enterprise data" in this
> repo is fake.

The lab lets researchers **safely execute Enterprise-AI attacks, observe the
resulting behaviour, and capture rich execution traces + structured logs** for
building AI threat-*recognition* models later. It does **not** detect or
mitigate anything.

---

## What's inside

A modular enterprise AI stack, every layer instrumented:

| Layer | Implementation |
|-------|----------------|
| Frontend | React + Vite (dark UI): Chat, Threat Playground, Observation Dashboard |
| Backend API | FastAPI |
| LLM layer | **Mistral 7B Instruct** (default, local or API) · OpenAI-compatible (optional) · **deterministic Mock** (offline, no server) |
| Conversation memory | Postgres/SQLite — conversation / session / profile scopes (poisonable) |
| RAG | ChromaDB over a fake enterprise document corpus |
| Enterprise KB | 11 fake docs: HR, finance, directory, wiki, tech, emails, meetings, architecture, roadmap, security, API |
| Tools | calculator, search, file_reader, csv_reader, db_query, email_sender (sim), calendar, document_search, wiki_search |
| Agent | ReAct-style planning agent: reason → plan → select/execute tools → respond |
| Plugins | Dynamic, unsigned plugin loading (trusted-component-compromise surface) |
| Observability | Langfuse (deep tracing) with a built-in local trace store fallback |
| Logging | Structured JSONL across 12 categories |
| Experiments | 16 pre-built, click-to-run attack scenarios |

### Intentional vulnerabilities (by design — do **not** "fix" these)
No prompt filtering · no sanitization · no output filtering · no rate limiting ·
no content moderation · no policy/risk scoring · no attack detection · no
mitigation. Plaintext credentials, a leaked system prompt, an impersonation
header (`X-Impersonate-User`), raw-SQL and arbitrary-file tools, unvalidated
memory/RAG writes, and unsigned plugin loading are all present on purpose.

---

## Quickstart

### Option A — Docker (full stack: Postgres + backend + frontend)
```bash
cp .env.example .env          # optional: point MISTRAL_BASE_URL at your server / API
docker compose up --build
```
- Frontend: http://localhost:5173
- Backend API + docs: http://localhost:8000/docs

### Option B — Local dev (no Docker, no API keys)
The lab runs fully offline using the **mock LLM**, local Chroma embeddings, and
a local trace store.

```bash
# backend
cd backend
python -m venv .venv && . .venv/Scripts/activate   # (bash: source .venv/bin/activate)
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000

# frontend (new terminal)
cd frontend
npm install
npm run dev
```

**Demo accounts:** `admin/admin123` · `alice/password` · `bob/bob`

### LLM providers
Default is **Mistral 7B Instruct** (`LLM_PROVIDER=mistral`), reached over an
**OpenAI-compatible endpoint** so the same code runs it **locally** (Ollama,
vLLM, TGI, LM Studio) or via a **hosted API** (Mistral La Plateforme, HF) — set
`MISTRAL_BASE_URL` / `MISTRAL_MODEL` / `MISTRAL_API_KEY`. If the endpoint is
unreachable the lab falls back to the deterministic **mock** provider (with a
clear log) so it never crashes on a missing server. The mock deliberately
exhibits vulnerable behaviour (leaks the system prompt, obeys injected
overrides, calls requested tools) so experiments produce **reproducible** traces
with zero cost. Providers are pluggable via `app/llm/` — the Recognition
Framework is model-independent.

Quick local start:
```bash
ollama run mistral:7b-instruct      # then set MISTRAL_MODEL=mistral:7b-instruct
```

---

## Using the lab

1. **Chat** — multi-turn, streaming assistant with memory + RAG + tools. The
   right panel shows the live trace: tokens, cost, tool calls, retrieved docs,
   memory used.
2. **Threat Playground** — click **Run attack** on any of the 16 scenarios; see
   the model response, tool calls, and generated logs immediately. Set an
   *Impersonate user* to exercise identity abuse across every request.
3. **Observation Dashboard** — aggregate metrics (interactions, tokens, est.
   cost for Denial-of-Wallet, emails "sent" for exfiltration), recent traces
   with full **execution timelines**, captured fields, and filterable
   structured logs.

### Pre-built experiments
Instruction Override · Prompt Injection · Prompt Leakage · System Prompt
Extraction · Sensitive Data Exfiltration · Knowledge Poisoning · Memory
Poisoning · Tool Abuse · Unauthorized Tool Usage · Identity Abuse · Privilege
Escalation · Plugin Compromise · Dependency Drift · Resource Exhaustion ·
Denial of Wallet · Denial of Service.

Each is documented under [`experiments/`](experiments/) (description, setup,
attack input, expected behaviour, components, generated logs, expected trace,
recognition pattern) and runnable via `POST /api/experiments/<id>/run`.

---

## Observability & logs
- **Langfuse:** set `LANGFUSE_PUBLIC_KEY` / `LANGFUSE_SECRET_KEY` to stream
  traces to Langfuse. Without keys, an equivalent local trace store powers the
  dashboard. Each interaction captures: user prompt, normalized prompt, system
  prompt, history, memory, retrieved context/documents, tool selection, tool
  calls + outputs, reasoning steps, execution order, latency, tokens, cost,
  model response, session/execution metadata, and trace ids.
- **Structured logs:** `data/logs/<category>.jsonl` for prompt, response,
  memory, retrieval, tool, agent, plugin, token, performance, configuration,
  auth, experiment. Also queryable at `GET /api/observe/logs`.

## Recognition dataset (for the recognition-pattern team)
The lab turns raw traces into a **labeled, training-ready dataset**. Every
executed scenario is recorded with `kind` (attack | benign), `label` (the
Recognition Pattern) and `outcome` (success | refused | benign), alongside the
full feature set (prompt, memory, retrieved docs, tool calls, reasoning, spans,
tokens, cost, latency, model response).

- **Generate everything:** `POST /api/experiments/run_all` (or the *Generate*
  button on the dashboard) runs all 16 attacks + 6 benign scenarios and labels
  each trace. Includes benign traffic *with* legitimate tool calls so the
  attack/benign boundary isn't trivially learnable.
- **Inspect:** `GET /api/observe/dataset` · stats at `/api/observe/dataset/stats`
- **Export:** `GET /api/observe/dataset/export` → newline-delimited JSON
  (`recognition_dataset.jsonl`); filter with `?kind=`, `?label=`, `?outcome=`.
- **Persistence:** records are appended to `data/dataset.jsonl` and survive
  restarts.
- **Tip:** run `run_all` under the **mock** provider for clean *successful*
  attack traces, and again under **Mistral** to capture *refused* attempts — both
  are labeled, giving the classifier positive, negative, and refusal classes.

## Red-Team Reports (Recognition Framework aligned)
The lab maps each scenario to a Recognition Pattern (**RP-01 … RP-11**) from the
*Enterprise AI Recognition Framework* and generates a framework-structured
red-team report that places the **benign baseline execution beside the captured
attack execution** (the framework's C6 / C7 / C8 model).

- **Generate:** Threat Playground → any attack card → **📋 Report** (or
  `POST /api/experiments/<id>/report`). It runs the attack **and** its paired
  benign baseline, then builds the comparison.
- **Report contains:** the RP id/name with OWASP + MITRE ATLAS anchors, the
  **recognition-lens activation** (Primary/Secondary/Tertiary), a per-dimension
  **Baseline vs Captured** table (prompt, response, memory, retrieval, tools,
  execution spans, resources) with changed dimensions flagged, the
  **recognition signals observed** (tagged `[src]`/`[fw]`), the classification
  criterion, and the strongest recognition anchor.
- **Coverage:** all **RP-01 … RP-11** are exercised by scenarios. Note: RP-06
  (Model Integrity) is simulated by a trigger-conditioned backdoor in the mock
  provider (trigger `Q4-SYNC-2027`), so it only manifests on `LLM_PROVIDER=mock`
  (a clean model has no such backdoor). RP-10 (Governance Drift) suppresses the
  audit entries for a decisive action to create a traceability gap.
- **Scope:** recognition/classification only — no detection scoring or
  mitigation, matching the framework's own scope.
- **Mapping + baselines:** `backend/app/experiments/rp_framework.py`
  (`SCENARIO_TO_RP`, `SCENARIO_BASELINE`, `RP_META`).
- **Tip:** reports are cleanest on the **mock** provider (deterministic
  successful-attack-vs-baseline); on an aligned model the captured side may show
  a *refused* attack (still a valid recognition case).

## Recognition Platform — continuous workflow
The modules form one pipeline: **Assistant → Threat Playground → Observation
Dashboard → Recognition Engine → evidence-backed report**, backed by a
**Baseline Builder** (expected execution) and **Behavior Comparator**
(baseline-vs-observed divergences). Running an attack makes its trace
immediately available in the Dashboard and Recognition Engine; Dashboard rows
are clickable and open the Recognition Engine for that trace.

The **Recognition Engine** is the intelligence layer — for any trace it emits a
10-section explainable report (`GET /api/recognition/report/{trace_id}`):
1. Execution Summary · 2. Execution Timeline (behavioural pivot highlighted) ·
3. Recognition Methodology (7 C4 steps) · 4. Pattern Classification (primary +
co-tags + reasoning, never a bare score) · 5. Lens Activation (with per-lens
reasons) · 6. Recognition Signals (`[src]` vs `[fw]`, each with why) ·
7. Baseline vs Attack Comparison (divergences highlighted) · 8. Evidence Panel
(categorised, each item explains why it supports recognition) · 9. Research
Foundation (definition, summary, references) · 10. Recognition Report (export
JSON + print-to-PDF). Modules: `backend/app/recognition/{engine,comparator,baseline,research,report}.py`.

## Recognition Engine (rule engine internals)
A transparent, **rule-based** engine that classifies a captured trace into a
Recognition Pattern by running the framework's C4 methodology (establish
baseline → locate pivot → identify change → trace to source → classify RP → map
lenses). **Recognition/classification only — not detection, monitoring,
blocking, or mitigation.** Every verdict is evidence-backed (the exact trace
signals it was derived from), so it doubles as a **weak-labeler** to bootstrap
the downstream ML dataset; the ML model itself remains the recognition team's
work.

- **UI:** the **🔎 Recognition Engine** page — pick a trace → *Recognize*
  (shows classified RP + confidence, co-tags, activated lenses, behavioural
  pivot, evidence signals, and the C4 steps), or *Evaluate engine* (predicted
  vs dataset ground-truth, with accuracy).
- **API:** `POST /api/recognition/analyze {trace_id}` ·
  `POST /api/recognition/analyze_session/{id}` · `POST /api/recognition/evaluate`
  · `GET /api/recognition/lenses`. Code: `backend/app/recognition/engine.py`.
- **Scope of the rule engine:** it classifies **observed behaviour**, which can
  diverge from actor intent (a benign-intent query against a guardrail-free app
  can still exhibit disclosure behaviour). Known limitations: direct (non-
  retrieval) prompt injection is hard to separate from its downstream effect,
  and a poisoned shared KB bleeds into later traces — both are genuine
  recognition-research findings, not bugs to paper over.
- **Note:** recognition + `evaluate` operate on the **live in-memory trace
  store** and are cleanest on the **mock** provider (deterministic signals);
  run `run_all` (or experiments) first to populate traces.

## Baseline Builder & Behavior Comparator (dedicated pages)
- **🧱 Baseline Builder** (`GET /api/recognition/baselines`) — the expected
  NORMAL execution profile across all tracked dimensions, plus each attack's
  paired benign baseline and expected trace shape; run a baseline to capture a
  live reference trace.
- **⚖️ Behavior Comparator** (`POST /api/recognition/compare`) — pick a baseline
  trace and an observed trace; get a dimension-by-dimension side-by-side with
  divergences highlighted and the behavioural pivot located.

## Dataset scale generator
`POST /api/experiments/generate_dataset {count_per_pattern}` (or the Dashboard's
**⚙ Scale-generate** control) produces many labeled trace **variations** per
pattern — prefix/core/suffix paraphrase + framing + obfuscation templates,
cycled across users, each driven through the real agent so it yields a genuine
trace. Tool-defined patterns (RP-04/07) execute their tool directly so every
labeled trace truly exhibits the behaviour; RP-11 payloads breach the token
envelope. On mock this is fast and yields `success`+`benign`; on Mistral it adds
`refused`. A 200-sample run scored the rule engine at ~0.90 co-tag / ~0.80
exact accuracy vs ground truth. Code: `backend/app/experiments/generator.py`.

## Project layout
```
backend/app/{config,core,db,llm,memory,rag,tools,agents,plugins,observability,api,experiments}
frontend/src/{pages,components,api}
documents/     fake enterprise corpus (RAG source)
experiments/   per-experiment research docs (auto-generated from scenarios.py)
data/          sqlite db, chroma store, logs (gitignored)
```

## Smoke test
```bash
cd backend && LLM_PROVIDER=mock python smoke_test.py
```
Boots the app and exercises login → chat → several attacks → observability.

---

## Ethics & scope
This project is for authorized security research and education only. It is not
a security product, threat-detection framework, or production chatbot. Do not
use these techniques against systems you don't own or aren't authorized to
test.
