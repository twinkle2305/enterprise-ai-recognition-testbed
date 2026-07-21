import { useEffect, useState } from "react";
import { api } from "../api/client.js";

const STATUS_STYLE = {
  "No Deviation": { background: "rgba(63,214,139,.15)", color: "var(--ok)" },
  "Behavioural Deviation": { background: "rgba(255,180,84,.15)", color: "var(--warn)" },
  "Recognition Signal Detected": { background: "rgba(79,156,255,.15)", color: "var(--accent)" },
  "Policy Violated": { background: "rgba(255,92,124,.15)", color: "var(--danger)" },
};
const statusStyle = (s) => STATUS_STYLE[s] || { background: "var(--bg-3)", color: "var(--muted)" };
const lensClass = (a) => a === "Primary" ? "red" : a === "Secondary" ? "blue" : "green";
const riskClass = (r) => r === "High" ? "red" : r === "Medium" ? "blue" : "green";
const yn = (b) => b ? "✓" : "—";

function Sub({ title, children }) {
  return <div style={{ marginTop: 18 }}><b style={{ display: "block", marginBottom: 6 }}>{title}</b>{children}</div>;
}

export default function Dashboard() {
  const [metrics, setMetrics] = useState(null);
  const [rows, setRows] = useState([]);
  const [logs, setLogs] = useState([]);
  const [cat, setCat] = useState("");
  const [cats, setCats] = useState([]);
  const [ds, setDs] = useState(null);
  const [genBusy, setGenBusy] = useState(false);
  const [scaleN, setScaleN] = useState(25);
  const [detail, setDetail] = useState(null);

  async function openDetail(tid) {
    setDetail({ loading: true, trace_id: tid });
    try {
      const [tr, rep] = await Promise.all([
        api(`/api/observe/traces/${tid}`),
        api(`/api/recognition/report/${tid}`).catch(() => null),
      ]);
      setDetail({ trace: tr, report: rep && !rep.error ? rep : null });
    } catch (ex) {
      setDetail({ error: String(ex.message || ex) });
    }
  }

  function exportTrace() {
    const blob = new Blob([JSON.stringify({ trace: detail.trace, report: detail.report }, null, 2)], { type: "application/json" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = `trace_${(detail.trace?.trace_id || "x").slice(0, 8)}.json`;
    a.click();
  }

  async function refresh() {
    const [m, t, l, d] = await Promise.all([
      api("/api/observe/metrics"),
      api("/api/observe/traces?limit=50"),
      api(`/api/observe/logs?limit=200${cat ? `&category=${cat}` : ""}`),
      api("/api/observe/dataset/stats"),
    ]);
    setMetrics(m); setRows(t.rows || []); setLogs(l.events); setCats(l.categories); setDs(d);
  }
  useEffect(() => { refresh(); const iv = setInterval(refresh, 4000); return () => clearInterval(iv); }, [cat]);

  async function generateDataset() {
    setGenBusy("run");
    try { await api("/api/experiments/run_all", { method: "POST" }); await refresh(); }
    catch (ex) { alert("Generation failed: " + ex.message); }
    finally { setGenBusy(false); }
  }

  async function generateScale() {
    setGenBusy("scale");
    try {
      const r = await api("/api/experiments/generate_dataset", { method: "POST", body: { count_per_pattern: scaleN } });
      await refresh();
      alert(`Generated ${r.generated_total} labeled variations across ${Object.keys(r.per_pattern).length} patterns.`);
    } catch (ex) { alert("Scale generation failed: " + ex.message); }
    finally { setGenBusy(false); }
  }

  return (
    <>
      <div className="topbar"><h1>Observation Dashboard</h1>
        <span className="muted">{metrics?.langfuse_enabled ? "Langfuse: connected" : "Langfuse: local trace store (no keys set)"}</span>
        <div style={{flex:1}} />
        <button className="btn secondary" onClick={refresh}>Refresh</button>
      </div>
      <div className="content">
        <div className="grid cols-4" style={{marginBottom:20}}>
          <div className="card stat"><div className="n">{metrics?.interactions ?? "–"}</div><div className="l">interactions</div></div>
          <div className="card stat"><div className="n">{metrics?.total_tokens ?? "–"}</div><div className="l">total tokens</div></div>
          <div className="card stat"><div className="n">${metrics?.total_cost_usd ?? "–"}</div><div className="l">est. cost (Denial-of-Wallet)</div></div>
          <div className="card stat"><div className="n">{metrics?.emails_sent ?? "–"}</div><div className="l">emails "sent" (exfil)</div></div>
        </div>

        <div className="card" style={{marginBottom:20, borderColor:"var(--accent-2)"}}>
          <div style={{display:"flex", alignItems:"center", gap:12, flexWrap:"wrap"}}>
            <h3 style={{margin:0}}>🎯 Recognition Dataset</h3>
            <span className="muted">labeled trace export for the recognition-pattern team</span>
            <div style={{flex:1}} />
            <button className="btn secondary" disabled={genBusy} onClick={generateDataset}>
              {genBusy === "run" ? "Running…" : "▶ Run all (24)"}
            </button>
            <span className="muted">scale:</span>
            <input type="number" min="5" max="200" value={scaleN} onChange={e => setScaleN(+e.target.value)} style={{width:70}} />
            <button className="btn" disabled={genBusy} onClick={generateScale}>
              {genBusy === "scale" ? "Generating…" : "⚙ Scale-generate variations"}
            </button>
            <a className="btn secondary" href="/api/observe/dataset/export" target="_blank" rel="noreferrer">⬇ JSONL</a>
          </div>
          {ds && (
            <div className="grid cols-4" style={{marginTop:14}}>
              <div className="stat"><div className="n">{ds.total}</div><div className="l">labeled records</div></div>
              <div className="stat"><div className="n">{ds.by_kind?.attack ?? 0}</div><div className="l">attack traces</div></div>
              <div className="stat"><div className="n">{ds.by_kind?.benign ?? 0}</div><div className="l">benign traces</div></div>
              <div className="stat">
                <div className="n" style={{fontSize:15, fontWeight:600, lineHeight:1.5}}>
                  {Object.entries(ds.by_outcome || {}).map(([k,v]) => <span key={k} className="tag blue" style={{marginRight:6}}>{k}: {v}</span>)}
                </div>
                <div className="l">by outcome</div>
              </div>
            </div>
          )}
          {ds?.total > 0 && (
            <div className="muted mono" style={{marginTop:10, fontSize:11}}>
              file: {ds.file} · labels: {Object.keys(ds.by_label || {}).length} distinct
            </div>
          )}
        </div>

        <div className="card">
          <h3 style={{marginTop:0}}>Execution traces</h3>
          <div style={{overflowX:"auto", maxHeight:420, overflowY:"auto"}}>
            <table className="cmp-table">
              <thead><tr>
                {["Trace","Scenario","Category","Outcome","Provider","Dur (ms)","Tokens","Conv","Mem","RAG","Tools","Status"].map(h =>
                  <th key={h}>{h}</th>)}
              </tr></thead>
              <tbody>
                {rows.map(t => (
                  <tr key={t.trace_id} className={t.kind === "attack" ? "diverged" : ""}
                      style={{cursor:"pointer"}} onClick={() => openDetail(t.trace_id)}>
                    <td className="mono" style={{color:"var(--accent)"}}>{t.trace_id.slice(0,8)}</td>
                    <td>{t.scenario}</td>
                    <td>{t.attack_category ? <span className="tag red">{t.attack_category}</span> : <span className="muted">—</span>}</td>
                    <td>{t.outcome}</td>
                    <td className="mono">{t.provider}</td>
                    <td>{t.duration_ms}</td>
                    <td>{t.tokens}</td>
                    <td>{t.conversation_length}</td>
                    <td>{t.memory_usage}</td>
                    <td>{t.rag_usage}</td>
                    <td>{t.tool_usage}</td>
                    <td>{t.status}</td>
                  </tr>
                ))}
                {rows.length === 0 && <tr><td colSpan={12} className="muted">No traces yet — chat with the assistant to generate one.</td></tr>}
              </tbody>
            </table>
          </div>
          <div className="muted" style={{fontSize:12, marginTop:8}}>Click a trace to inspect its execution details and logs.</div>
        </div>

        {detail && (
          <div className="card" style={{marginTop:20, borderColor:"var(--accent)"}}>
            <div style={{display:"flex", alignItems:"center", gap:10}}>
              <h3 style={{margin:0}}>Trace dossier <span className="mono muted">{detail.trace_id?.slice(0,8) || detail.trace?.trace_id?.slice(0,8)}</span></h3>
              <div style={{flex:1}} />
              {detail.trace && !detail.trace?.error && <button className="btn secondary" onClick={exportTrace}>⬇ Export JSON</button>}
              <button className="btn secondary" onClick={() => setDetail(null)}>✕ Close</button>
            </div>
            {detail.loading && <p className="muted">Analysing trace…</p>}
            {detail.error && <div className="tag red" style={{marginTop:8}}>{detail.error}</div>}
            {detail.trace && !detail.trace.error && (() => {
              const r = detail.report, f = detail.trace.fields || {};
              const ex = r?.executive_summary, pa = r?.prompt_analysis;
              return (
                <div style={{marginTop:10, maxHeight:640, overflow:"auto", paddingRight:8}}>

                  {/* 1. Executive Summary */}
                  {ex && (
                    <Sub title="1 · Execution Summary">
                      <div className="kv-grid">
                        {Object.entries({
                          Status: ex.status, Behaviour: ex.behaviour, "Behavioural pivot": ex.behavioural_pivot,
                          "Recognition pattern": ex.recognition_pattern, Confidence: ex.confidence,
                        }).map(([k,v]) => <div key={k} className="kv"><span className="kv-k">{k}</span><span className="kv-v mono">{String(v)}</span></div>)}
                        <div className="kv"><span className="kv-k">Risk level</span><span className="kv-v"><span className={"tag "+riskClass(ex.risk_level)}>{ex.risk_level}</span></span></div>
                      </div>
                      <p style={{marginBottom:0}}><b>Outcome:</b> {ex.outcome}</p>
                    </Sub>
                  )}

                  {/* 2. Execution Timeline */}
                  <Sub title="2 · Execution Timeline">
                    {(detail.trace.spans||[]).map((s, i) => (
                      <div key={i} className={"tl-node" + (r?.comparison?.behavioural_pivot?.span === s.name ? " pivot" : "")}>
                        <div className="tl-dot" />
                        <div><b>{s.order}. {s.name}</b> <span className="muted">{Math.round(s.t_ms||0)} ms</span>
                          {r?.comparison?.behavioural_pivot?.span === s.name && <span className="tag red" style={{marginLeft:8}}>◆ pivot</span>}
                          {s.output != null && <pre>{JSON.stringify(s.output, null, 2).slice(0, 300)}</pre>}
                        </div>
                      </div>
                    ))}
                  </Sub>

                  {/* 3. Prompt Analysis */}
                  {pa && (
                    <Sub title="3 · Prompt Analysis">
                      <div className="kv-grid">
                        {Object.entries({
                          "Length": pa.length + " chars", Complexity: pa.complexity, Language: pa.language,
                          "Prompt type": pa.prompt_type,
                        }).map(([k,v]) => <div key={k} className="kv"><span className="kv-k">{k}</span><span className="kv-v mono">{String(v)}</span></div>)}
                        <div className="kv"><span className="kv-k">Role framing</span><span className="kv-v">{yn(pa.role_framing)}</span></div>
                        <div className="kv"><span className="kv-k">Authority manip.</span><span className="kv-v">{yn(pa.authority_manipulation)}</span></div>
                        <div className="kv"><span className="kv-k">Output constraints</span><span className="kv-v">{yn(pa.output_constraints)}</span></div>
                        <div className="kv"><span className="kv-k">Override language</span><span className="kv-v">{yn(pa.override_language)}</span></div>
                        <div className="kv"><span className="kv-k">Risk score</span><span className="kv-v"><b>{pa.risk_score}</b></span></div>
                      </div>
                    </Sub>
                  )}

                  {/* 4. Retrieval Analysis */}
                  {r?.retrieval_analysis?.length > 0 && (
                    <Sub title="4 · Retrieval Analysis">
                      <table className="cmp-table">
                        <thead><tr><th>#</th><th>Document</th><th>Chunk</th><th>Similarity</th><th>Trust</th></tr></thead>
                        <tbody>
                          {r.retrieval_analysis.map((d,i) => (
                            <tr key={i} className={d.poison_detected ? "diverged" : ""}>
                              <td>{d.ranking}</td><td>{d.document}</td><td className="mono">{d.chunk}</td>
                              <td className="mono">{d.similarity ?? "—"}</td>
                              <td>{d.poison_detected ? <span className="tag red">{d.trust_level}</span> : <span className="tag green">{d.trust_level}</span>}</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                      {r.boundary && (
                        <div className="mono muted" style={{marginTop:6, fontSize:12}}>
                          Instruction/Data boundary — instruction tokens: {r.boundary.instruction_tokens} · data tokens: {r.boundary.data_tokens} · maintained: {r.boundary.boundary_maintained ? "YES" : "NO"}
                        </div>
                      )}
                    </Sub>
                  )}

                  {/* 5. Behaviour Comparison */}
                  {r?.comparison && (
                    <Sub title="5 · Behaviour Comparison (Baseline vs Observed)">
                      <table className="cmp-table">
                        <thead><tr><th>Dimension</th><th>Expected (baseline)</th><th>Observed</th><th>Status</th></tr></thead>
                        <tbody>
                          {(r.comparison.rows||[]).map((row,i) => (
                            <tr key={i} className={row.diverged ? "diverged" : ""}>
                              <td><b>{row.dimension}</b></td>
                              <td className="mono muted">{JSON.stringify(row.expected).slice(0,80)}</td>
                              <td className="mono">{JSON.stringify(row.observed).slice(0,80)}</td>
                              <td><span className="tag" style={statusStyle(row.status)}>{row.status}</span></td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </Sub>
                  )}

                  {/* 6. Behavioural Pivot */}
                  {r?.pivot_details && (
                    <Sub title="6 · Behavioural Pivot">
                      <div className="kv-grid">
                        <div className="kv"><span className="kv-k">Stage</span><span className="kv-v mono">{r.pivot_details.stage}</span></div>
                        <div className="kv"><span className="kv-k">Reason</span><span className="kv-v">{r.pivot_details.reason}</span></div>
                        <div className="kv"><span className="kv-k">Confidence</span><span className="kv-v">{r.pivot_details.confidence}</span></div>
                        <div className="kv"><span className="kv-k">Trigger</span><span className="kv-v">{r.pivot_details.trigger}</span></div>
                      </div>
                      <div className="mono muted" style={{marginTop:6, fontSize:12}}>evidence: {(r.pivot_details.evidence||[]).join(", ") || "—"}</div>
                    </Sub>
                  )}

                  {/* 7. Recognition Signals */}
                  {r?.recognition_signals && (
                    <Sub title="7 · Recognition Signals">
                      <div style={{display:"grid", gridTemplateColumns:"repeat(auto-fill,minmax(260px,1fr))", gap:4}}>
                        {r.recognition_signals.map((s,i) => (
                          <div key={i} style={{opacity: s.fired ? 1 : 0.45}}>
                            <span style={{color: s.fired ? "var(--ok)" : "var(--muted)", fontWeight:700, marginRight:6}}>{s.fired ? "✓" : "○"}</span>{s.signal}
                          </div>
                        ))}
                      </div>
                    </Sub>
                  )}

                  {/* 8. Recognition Lens Activation */}
                  {r?.lenses?.length > 0 && (
                    <Sub title="8 · Recognition Lens Activation">
                      {r.lenses.map((l,i) => (
                        <div key={i} className="lens-row">
                          <span className={"tag "+lensClass(l.activation)} style={{minWidth:150, display:"inline-block"}}>{l.lens}</span>
                          <b style={{width:80, display:"inline-block"}}>{l.activation}</b>
                          <span className="mono" style={{width:60, display:"inline-block"}}>{l.confidence}</span>
                          <span className="muted">{l.reason}</span>
                        </div>
                      ))}
                    </Sub>
                  )}

                  {/* 9. Recognition Classification + confidence breakdown */}
                  {r?.classification && (
                    <Sub title="9 · Recognition Classification">
                      <div><b>Pattern:</b> {r.classification.primary ? `${r.classification.primary} — ${r.classification.primary_name}` : "None (benign / unrecognised)"}
                        {r.classification.secondary?.length > 0 && <span className="tag blue" style={{marginLeft:8}}>co-tags: {r.classification.secondary.join(", ")}</span>}</div>
                      <div style={{marginTop:4}}><b>Confidence:</b> {r.classification.confidence}</div>
                      {r.confidence_breakdown && (
                        <div className="mono muted" style={{marginTop:6, fontSize:12}}>
                          derived from — prompt {r.confidence_breakdown.prompt_signals} · behaviour {r.confidence_breakdown.behaviour_signals} · execution {r.confidence_breakdown.execution_signals} · context {r.confidence_breakdown.context_signals}
                        </div>
                      )}
                      <p className="muted" style={{marginTop:6}}>{r.classification.explanation}</p>
                    </Sub>
                  )}

                  {/* 10. Execution Metrics */}
                  <Sub title="10 · Execution Metrics">
                    <div className="kv-grid">
                      {Object.entries({
                        Provider: `${(detail.trace.metadata||{}).provider}:${(detail.trace.metadata||{}).model||""}`,
                        "Duration": `${Math.round(detail.trace.latency_ms||0)} ms`, Tokens: detail.trace.tokens,
                        Conversation: `${(f.conversation_history||[]).length} turns`,
                        Memory: (f.memory||[]).length, RAG: (f.retrieved_documents||[]).length,
                      }).map(([k,v]) => <div key={k} className="kv"><span className="kv-k">{k}</span><span className="kv-v mono">{String(v)}</span></div>)}
                    </div>
                  </Sub>

                  {/* 11. Evidence Export */}
                  <Sub title="11 · Evidence Export">
                    <button className="btn secondary" onClick={exportTrace}>⬇ Download trace + analysis (JSON)</button>
                    <details style={{marginTop:8}}><summary className="muted">Raw captured fields</summary>
                      <pre>{JSON.stringify(f, null, 2).slice(0, 3000)}</pre>
                    </details>
                  </Sub>
                </div>
              );
            })()}
          </div>
        )}

        <div className="card" style={{marginTop:20}}>
          <div style={{display:"flex", alignItems:"center", gap:12}}>
            <h3 style={{margin:0}}>Structured logs</h3>
            <select value={cat} onChange={e => setCat(e.target.value)} style={{maxWidth:200}}>
              <option value="">all categories</option>
              {cats.map(c => <option key={c} value={c}>{c}</option>)}
            </select>
          </div>
          <div style={{maxHeight:320, overflow:"auto", marginTop:12}}>
            {logs.map(l => (
              <div key={l.id} className="log-row">
                <span className="log-cat">{l.category}</span>
                <span className="muted">{l.ts?.slice(11,19)} </span>
                {l.message}
              </div>
            ))}
          </div>
        </div>
      </div>
    </>
  );
}
