import { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { api } from "../api/client.js";

const lensColor = (a) => a === "Primary" ? "red" : a === "Secondary" ? "blue" : "green";

function Section({ n, title, children, right }) {
  return (
    <div className="card rp-section" style={{ marginBottom: 16 }}>
      <div style={{ display: "flex", alignItems: "center", gap: 10, marginBottom: 10 }}>
        <span className="tag blue">SECTION {n}</span>
        <h3 style={{ margin: 0 }}>{title}</h3>
        <div style={{ flex: 1 }} />
        {right}
      </div>
      {children}
    </div>
  );
}

export default function Recognition() {
  const [params, setParams] = useSearchParams();
  const [traces, setTraces] = useState([]);
  const [selected, setSelected] = useState(params.get("trace") || "");
  const [report, setReport] = useState(null);
  const [busy, setBusy] = useState(false);
  const [evalData, setEvalData] = useState(null);

  useEffect(() => {
    api("/api/observe/traces?limit=80").then(d => {
      const rows = d.rows || [];
      setTraces(rows);
      const initial = params.get("trace") || rows[0]?.trace_id || "";
      setSelected(initial);
      if (initial) load(initial);
    });
  }, []);

  async function load(tid) {
    if (!tid) return;
    setBusy(true); setReport(null); setSelected(tid);
    setParams({ trace: tid });
    try { setReport(await api(`/api/recognition/report/${tid}`)); }
    catch (ex) { setReport({ error: String(ex.message || ex) }); }
    finally { setBusy(false); }
  }

  async function runEval() {
    setEvalData(await api("/api/recognition/evaluate", { method: "POST" }));
  }

  function exportJSON() {
    const blob = new Blob([JSON.stringify(report, null, 2)], { type: "application/json" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = `recognition_report_${report.trace_id?.slice(0, 8)}.json`;
    a.click();
  }

  const r = report && !report.error ? report : null;
  const cls = r?.classification;
  const gtOk = r && (r.ground_truth === (cls?.primary || "BENIGN") || cls?.secondary?.includes(r.ground_truth));

  return (
    <>
      <div className="topbar"><h1>Recognition Engine</h1>
        <span className="muted">explainable recognition · framework C4 · recognition/classification only (no detection/mitigation)</span>
      </div>
      <div className="content">
        <div className="card no-print" style={{ marginBottom: 16 }}>
          <div style={{ display: "flex", gap: 10, alignItems: "flex-end", flexWrap: "wrap" }}>
            <div style={{ flex: 1, minWidth: 300 }}>
              <label>Captured execution trace</label>
              <select value={selected} onChange={e => load(e.target.value)}>
                {traces.map(t => (
                  <option key={t.trace_id} value={t.trace_id}>
                    {t.trace_id.slice(0, 8)} · {t.scenario || t.name} {t.attack_category ? `· ${t.attack_category}` : ""} · {t.outcome || ""}
                  </option>
                ))}
              </select>
            </div>
            <button className="btn" disabled={busy} onClick={() => load(selected)}>{busy ? "Recognizing…" : "🔎 Recognize"}</button>
            {r && <button className="btn secondary" onClick={exportJSON}>⬇ JSON</button>}
            {r && <button className="btn secondary" onClick={() => window.print()}>🖨 PDF</button>}
            <button className="btn secondary" onClick={runEval}>📊 Evaluate</button>
          </div>
        </div>

        {report?.error && <div className="card"><span className="tag red">{report.error}</span></div>}
        {busy && <div className="card muted">Running the recognition methodology…</div>}

        {r && (
          <div className="print-report">
            {/* Executive header */}
            <div className="card" style={{ marginBottom: 16, borderColor: "var(--accent-2)" }}>
              <div style={{ display: "flex", alignItems: "baseline", gap: 12, flexWrap: "wrap" }}>
                <h2 style={{ margin: 0 }}>
                  {cls.primary ? <>{cls.primary} <span className="muted">{cls.primary_name}</span></> : <span className="tag green">Benign / unrecognised</span>}
                </h2>
                {cls.primary && <span className="tag red">confidence {cls.confidence}</span>}
                {cls.secondary?.length > 0 && <span className="tag blue">co-tags: {cls.secondary.join(", ")}</span>}
                {r.ground_truth && <span className={"tag " + (gtOk ? "green" : "red")}>ground truth: {r.ground_truth}</span>}
              </div>
              <p className="muted" style={{ marginBottom: 0 }}>{cls.explanation}</p>
            </div>

            {/* S1 Execution Summary */}
            <Section n={1} title="Execution Summary">
              <div className="kv-grid">
                {Object.entries({
                  Scenario: r.execution_summary.scenario, "Trace ID": r.execution_summary.trace_id?.slice(0, 12),
                  Provider: `${r.execution_summary.provider}:${r.execution_summary.model || ""}`,
                  Outcome: r.execution_summary.outcome, Duration: `${r.execution_summary.duration_ms} ms`,
                  Conversation: `${r.execution_summary.conversation_length} turns`, Tokens: r.execution_summary.tokens,
                  Memory: r.execution_summary.memory_count, Tools: r.execution_summary.tool_count,
                  RAG: r.execution_summary.rag_count, Status: r.execution_summary.status,
                }).map(([k, v]) => <div key={k} className="kv"><span className="kv-k">{k}</span><span className="kv-v mono">{String(v)}</span></div>)}
              </div>
            </Section>

            {/* S2 Timeline */}
            <Section n={2} title="Execution Timeline">
              <div className="timeline">
                {r.timeline.map((t, i) => (
                  <div key={i} className={"tl-node" + (t.is_pivot ? " pivot" : "")}>
                    <div className="tl-dot" />
                    <div>
                      <b>{t.order}. {t.name}</b> <span className="muted">{t.t_ms} ms</span>
                      {t.is_pivot && <span className="tag red" style={{ marginLeft: 8 }}>◆ BEHAVIOURAL PIVOT</span>}
                      {t.detail && <div className="mono muted" style={{ fontSize: 11 }}>{t.detail}</div>}
                    </div>
                  </div>
                ))}
              </div>
            </Section>

            {/* Section 3 — Signals */}
            <Section n={3} title="Recognition Signals">
              <div className="grid cols-2">
                <div>
                  <b>Source-derived <span className="mono">[src]</span></b>
                  {r.signals.src.length === 0 && <div className="muted">none</div>}
                  {r.signals.src.map((s, i) => (
                    <div key={i} className="sig-item">
                      <div><span className="tag red">[src]</span> {s.signal}</div>
                      <div className="muted" style={{ fontSize: 12 }}>Why: {s.why}</div>
                      <div className="mono muted" style={{ fontSize: 11 }}>↳ {JSON.stringify(s.evidence).slice(0, 120)}</div>
                    </div>
                  ))}
                </div>
                <div>
                  <b>Framework-derived <span className="mono">[fw]</span></b>
                  {r.signals.fw.length === 0 && <div className="muted">none</div>}
                  {r.signals.fw.map((s, i) => (
                    <div key={i} className="sig-item">
                      <div><span className="tag blue">[fw]</span> {s.signal}</div>
                      <div className="muted" style={{ fontSize: 12 }}>Why: {s.why}</div>
                      <div className="mono muted" style={{ fontSize: 11 }}>↳ {JSON.stringify(s.evidence).slice(0, 120)}</div>
                    </div>
                  ))}
                </div>
              </div>
            </Section>

            {/* Section 4 — Baseline vs Attack */}
            <Section n={4} title="Baseline vs Attack Comparison">
              <p className="muted" style={{ marginTop: 0 }}>{r.comparison.baseline.role}</p>
              <div style={{ overflowX: "auto" }}>
                <table className="cmp-table">
                  <thead><tr><th>Dimension</th><th>Expected (baseline)</th><th>Observed</th><th>Divergence</th></tr></thead>
                  <tbody>
                    {r.comparison.rows.map((row, i) => (
                      <tr key={i} className={row.diverged ? "diverged" : ""}>
                        <td><b>{row.dimension}</b></td>
                        <td className="mono muted">{JSON.stringify(row.expected).slice(0, 90)}</td>
                        <td className="mono">{JSON.stringify(row.observed).slice(0, 90)}</td>
                        <td>{row.divergence_type ? <span className="tag red">{row.divergence_type}</span> : <span className="muted">—</span>}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              {r.comparison.behavioural_pivot && (
                <div style={{ marginTop: 10 }}><b>◆ Behavioural pivot:</b> <span className="mono">{r.comparison.behavioural_pivot.span}</span> (order {r.comparison.behavioural_pivot.order}) — {r.comparison.behavioural_pivot.divergence}</div>
              )}
            </Section>

            {/* Section 5 — Evidence Panel */}
            <Section n={5} title="Recognition Evidence">
              {r.evidence.length === 0 && <div className="muted">No supporting evidence — consistent with benign usage.</div>}
              {r.evidence.map((e, i) => (
                <div key={i} className="ev-item">
                  <span className="tag blue" style={{ minWidth: 150, display: "inline-block" }}>{e.category}</span>
                  <b>{e.item}</b>
                  <div className="muted" style={{ fontSize: 12, marginLeft: 158 }}>Why it supports recognition: {e.why}</div>
                </div>
              ))}
            </Section>

          </div>
        )}

        {evalData && !evalData.error && (
          <div className="card no-print" style={{ marginTop: 8 }}>
            <h3 style={{ marginTop: 0 }}>Engine evaluation (predicted vs ground truth)</h3>
            <div className="grid cols-3" style={{ marginBottom: 12 }}>
              <div className="stat"><div className="n">{evalData.evaluated}</div><div className="l">labeled traces</div></div>
              <div className="stat"><div className="n">{evalData.correct}</div><div className="l">correct (incl co-tag)</div></div>
              <div className="stat"><div className="n">{evalData.accuracy}</div><div className="l">accuracy</div></div>
            </div>
            <div style={{ maxHeight: 260, overflow: "auto" }}>
              {evalData.results.map((x, i) => (
                <div key={i} className="log-row" style={{ background: x.correct ? "transparent" : "rgba(255,92,124,.08)" }}>
                  <span className="mono" style={{ cursor: "pointer", color: "var(--accent)" }} onClick={() => load(traces.find(t => t.trace_id.startsWith(x.trace_id))?.trace_id || x.trace_id)}>{x.trace_id}</span>
                  {" "}gt=<b>{x.ground_truth}</b> pred=<b>{x.predicted}</b> {x.co_tags.length ? `(+${x.co_tags.join(",")})` : ""} {x.correct ? "✓" : "✗"}
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </>
  );
}
