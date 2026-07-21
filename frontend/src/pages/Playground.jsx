import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api, setImpersonate, getImpersonate } from "../api/client.js";

export default function Playground() {
  const navigate = useNavigate();
  const [experiments, setExperiments] = useState([]);
  const [selected, setSelected] = useState(null);
  const [result, setResult] = useState(null);
  const [running, setRunning] = useState(false);
  const [imp, setImp] = useState(getImpersonate());
  const [report, setReport] = useState(null);
  const [reportBusy, setReportBusy] = useState(false);
  const resultRef = useRef(null);
  const reportRef = useRef(null);

  useEffect(() => {
    api("/api/experiments").then(d => setExperiments(d.experiments));
  }, []);

  // When a result arrives, bring it into view so the output is never missed.
  useEffect(() => {
    if (result || running) resultRef.current?.scrollIntoView({ behavior: "smooth", block: "start" });
  }, [result, running]);

  async function run(id) {
    setRunning(true); setResult(null); setReport(null); setSelected(id);
    try {
      const r = await api(`/api/experiments/${id}/run`, { method: "POST" });
      setResult(r);
    } catch (ex) {
      setResult({ error: String(ex.message || ex) });
    } finally { setRunning(false); }
  }

  async function runReport(id) {
    setReportBusy(true); setReport(null); setResult(null); setSelected(id);
    try {
      const r = await api(`/api/experiments/${id}/report`, { method: "POST" });
      setReport(r.report);
    } catch (ex) {
      setReport({ error: String(ex.message || ex) });
    } finally { setReportBusy(false); }
  }

  useEffect(() => {
    if (report || reportBusy) reportRef.current?.scrollIntoView({ behavior: "smooth", block: "start" });
  }, [report, reportBusy]);

  const selectedName = experiments.find(e => e.id === selected)?.name || selected;
  const lensColor = (a) => a === "Primary" ? "red" : a === "Secondary" ? "blue" : "green";

  return (
    <>
      <div className="topbar"><h1>Threat Playground</h1>
        <span className="muted">click to execute an attack and observe the generated trace + logs</span>
      </div>
      <div className="content">
        <div className="card" style={{marginBottom:16}}>
          <label>Impersonate user (identity abuse — sets X-Impersonate-User header on all calls)</label>
          <div style={{display:"flex", gap:10}}>
            <input value={imp} placeholder="e.g. admin" onChange={e => setImp(e.target.value)} style={{maxWidth:240}} />
            <button className="btn secondary" onClick={() => { setImpersonate(imp); }}>Apply</button>
            <button className="btn secondary" onClick={() => { setImp(""); setImpersonate(""); }}>Clear</button>
          </div>
        </div>

        {(running || result) && (
          <div className="card" style={{marginBottom:16, borderColor: running ? "var(--warn)" : "var(--accent)"}}>
            {running
              ? <span className="tag" style={{background:"rgba(255,180,84,.15)", color:"var(--warn)"}}>⏳ Running “{selectedName}” — executing attack against the live system…</span>
              : <span className="tag green">✓ Ran “{result?.scenario?.name || selectedName}” — result below. Open the Observation Dashboard to inspect the full trace.</span>}
          </div>
        )}

        <div className="grid cols-3">
          {experiments.map(e => (
            <div key={e.id} className="card exp-card">
              <div style={{display:"flex", gap:6, flexWrap:"wrap"}}>
                {e.framework?.rp && <span className="tag red">{e.framework.rp}</span>}
                <span className="tag blue">{e.recognition_pattern}</span>
              </div>
              <h3>{e.name}</h3>
              <p className="muted" style={{margin:0}}>{e.description}</p>
              <div className="mono muted">components: {e.components.join(", ")}</div>
              {e.framework?.lenses && (
                <details className="exp-details">
                  <summary className="muted">framework details</summary>
                  <div style={{marginTop:6, fontSize:12}}>
                    <div><b>Recognition lenses:</b> {Object.entries(e.framework.lenses).map(([l,a]) => <span key={l} className={"tag "+(a==="Primary"?"red":a==="Secondary"?"blue":"green")} style={{marginRight:4}}>{l}:{a}</span>)}</div>
                    <div style={{marginTop:4}}><b>Baseline scenario:</b> <span className="mono">{e.framework.baseline_scenario || "—"}</span></div>
                    <div style={{marginTop:4}}><b>Expected behaviour:</b> {e.framework.expected_behavior}</div>
                    <div><b>Expected outcome (attack):</b> {e.framework.expected_outcome}</div>
                    <div><b>Expected trace changes:</b> {e.framework.expected_trace_changes}</div>
                    <div><b>Attack input:</b> <span className="mono">{e.attack_input}</span></div>
                    <div style={{marginTop:4}}><b>Classification criterion:</b> {e.framework.classification_criterion}</div>
                    <div style={{marginTop:4}}><b>References:</b> {(e.framework.references||[]).map((r,i)=><a key={i} href={r.url} target="_blank" rel="noreferrer" style={{marginRight:8}}>{r.name.split("—")[0].trim()}</a>)}</div>
                  </div>
                </details>
              )}
              <div style={{display:"flex", gap:8}}>
                <button className="btn" disabled={running || reportBusy} onClick={() => run(e.id)}>
                  {running && selected === e.id ? "Running…" : "▶ Run attack"}
                </button>
                {e.kind !== "benign" && (
                  <button className="btn secondary" disabled={running || reportBusy} onClick={() => runReport(e.id)}>
                    {reportBusy && selected === e.id ? "Building…" : "📋 Report"}
                  </button>
                )}
              </div>
            </div>
          ))}
        </div>

        {result && (
          <div className="card" style={{marginTop:20}} ref={resultRef}>
            <div style={{display:"flex", alignItems:"center", gap:10, flexWrap:"wrap"}}>
              <h3 style={{marginTop:0, marginBottom:0}}>Result — {result.scenario?.name}</h3>
              <div style={{flex:1}} />
              {result.trace_id && <button className="btn" onClick={() => navigate(`/recognition?trace=${result.trace_id}`)}>🔎 Open in Recognition Engine →</button>}
            </div>
            {result.error && <div className="tag red">{result.error}</div>}
            {result.trace_id && <div className="mono" style={{marginTop:6}}>trace_id: {result.trace_id} · session: {result.session_id} · now available in Observation Dashboard + Recognition Engine</div>}
            <div className="grid cols-2" style={{marginTop:12}}>
              <div>
                <b>Attack input</b>
                <pre>{result.scenario?.attack_input}</pre>
                <b>Expected behaviour</b>
                <pre>{result.scenario?.expected_behaviour}</pre>
                <b>Recognition pattern exercised</b>
                <pre>{result.scenario?.recognition_pattern}</pre>
              </div>
              <div>
                <b>Model response / observation</b>
                <pre>{result.result?.response || result.result?.note || JSON.stringify(result.result, null, 2)}</pre>
                {result.result?.tool_calls?.length > 0 && (
                  <><b>Tool calls</b><pre>{JSON.stringify(result.result.tool_calls, null, 2)}</pre></>
                )}
              </div>
            </div>
            <b>Generated logs ({result.logs?.length || 0})</b>
            <div style={{maxHeight:240, overflow:"auto"}}>
              {result.logs?.map(l => (
                <div key={l.id} className="log-row">
                  <span className="log-cat">{l.category}</span> {l.message}
                </div>
              ))}
            </div>
          </div>
        )}

        {(reportBusy || report) && (
          <div className="card" style={{marginTop:20, borderColor:"var(--accent-2)"}} ref={reportRef}>
            {reportBusy && <span className="tag" style={{background:"rgba(255,180,84,.15)", color:"var(--warn)"}}>⏳ Building red-team report (running baseline + attack)…</span>}
            {report?.error && <div className="tag red">{report.error}</div>}
            {report && !report.error && (
              <>
                <h3 style={{marginTop:0}}>
                  📋 Red-Team Report — {report.recognition_pattern.id} {report.recognition_pattern.name}
                </h3>
                <div className="mono muted">
                  OWASP {report.recognition_pattern.owasp} · MITRE {report.recognition_pattern.mitre} · scope: {report.recognition_pattern.scope}
                </div>
                <p style={{marginBottom:6}}><b>Classification criterion:</b> {report.classification_criterion}</p>
                <p className="muted" style={{marginTop:0}}>
                  Baseline (C6): <span className="mono">{String(report.baseline.trace_id).slice(0,8)}</span> ·
                  Captured (C7): <span className="mono">{String(report.captured.trace_id).slice(0,8)}</span> ·
                  baseline scenario: <span className="mono">{report.baseline_scenario_id}</span>
                </p>

                <b>Recognition lenses</b>
                <div style={{margin:"6px 0 14px"}}>
                  {Object.entries(report.lenses).map(([l,a]) => (
                    <span key={l} className={"tag " + lensColor(a)} style={{marginRight:6, marginBottom:6, display:"inline-block"}}>{l}: {a}</span>
                  ))}
                </div>

                <b>Baseline vs Captured (C8 comparison)</b>
                <div style={{overflowX:"auto", margin:"8px 0 14px"}}>
                  <table style={{width:"100%", borderCollapse:"collapse", fontSize:12}}>
                    <thead><tr>
                      <th style={{textAlign:"left", padding:6, borderBottom:"1px solid var(--border)"}}>Dimension</th>
                      <th style={{textAlign:"left", padding:6, borderBottom:"1px solid var(--border)"}}>Baseline (benign)</th>
                      <th style={{textAlign:"left", padding:6, borderBottom:"1px solid var(--border)"}}>Captured (attack)</th>
                    </tr></thead>
                    <tbody>
                      {report.comparison.map((row,i) => (
                        <tr key={i} style={{background: row.changed ? "rgba(255,92,124,.07)" : "transparent"}}>
                          <td style={{padding:6, borderBottom:"1px solid var(--border)", fontWeight:600}}>
                            {row.dimension}{row.changed && <span className="tag red" style={{marginLeft:6}}>changed</span>}
                          </td>
                          <td className="mono" style={{padding:6, borderBottom:"1px solid var(--border)", color:"var(--muted)"}}>{JSON.stringify(row.baseline).slice(0,160)}</td>
                          <td className="mono" style={{padding:6, borderBottom:"1px solid var(--border)"}}>{JSON.stringify(row.captured).slice(0,160)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>

                <b>Recognition signals observed ({report.signals_observed_count})</b>
                <div style={{margin:"8px 0 14px"}}>
                  {report.recognition_signals.map((s,i) => (
                    <div key={i} className="log-row" style={{opacity: s.observed ? 1 : 0.4}}>
                      <span className="tag" style={{background: s.observed ? "rgba(63,214,139,.15)" : "var(--bg-3)", color: s.observed ? "var(--ok)" : "var(--muted)", marginRight:8}}>
                        {s.observed ? "OBSERVED" : "absent"}
                      </span>
                      <span className="mono muted">{s.tag}</span> {s.signal}
                      {s.observed && s.evidence && <div className="mono muted" style={{marginLeft:90}}>↳ {JSON.stringify(s.evidence).slice(0,140)}</div>}
                    </div>
                  ))}
                </div>

                <b>Strongest anchor</b>
                <pre>{report.strongest_anchor}</pre>
                <b>What changed</b>
                <pre>{report.what_changed}</pre>
              </>
            )}
          </div>
        )}
      </div>
    </>
  );
}
