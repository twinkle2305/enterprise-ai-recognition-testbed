import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../api/client.js";

export default function Comparator() {
  const navigate = useNavigate();
  const [rows, setRows] = useState([]);
  const [baseId, setBaseId] = useState("");
  const [obsId, setObsId] = useState("");
  const [cmp, setCmp] = useState(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    api("/api/observe/traces?limit=80").then(d => {
      const r = d.rows || [];
      setRows(r);
      const benign = r.find(x => x.kind === "benign");
      const attack = r.find(x => x.kind === "attack");
      if (benign) setBaseId(benign.trace_id);
      if (attack) setObsId(attack.trace_id);
    });
  }, []);

  async function run() {
    if (!baseId || !obsId) return;
    setBusy(true); setCmp(null);
    try { setCmp(await api("/api/recognition/compare", { method: "POST", body: { baseline_trace_id: baseId, observed_trace_id: obsId } })); }
    catch (ex) { setCmp({ error: String(ex.message || ex) }); }
    finally { setBusy(false); }
  }

  const opt = (t) => `${t.trace_id.slice(0,8)} · ${t.kind === "attack" ? "⚔ " : "✓ "}${t.scenario} ${t.attack_category ? "· "+t.attack_category : ""}`;

  return (
    <>
      <div className="topbar"><h1>Behavior Comparator</h1>
        <span className="muted">baseline execution vs observed execution — where did behaviour diverge?</span>
      </div>
      <div className="content">
        <div className="card" style={{marginBottom:16}}>
          <div className="grid cols-2">
            <div>
              <label>Baseline execution (expected / benign)</label>
              <select value={baseId} onChange={e => setBaseId(e.target.value)}>
                {rows.map(t => <option key={t.trace_id} value={t.trace_id}>{opt(t)}</option>)}
              </select>
            </div>
            <div>
              <label>Observed execution (candidate attack)</label>
              <select value={obsId} onChange={e => setObsId(e.target.value)}>
                {rows.map(t => <option key={t.trace_id} value={t.trace_id}>{opt(t)}</option>)}
              </select>
            </div>
          </div>
          <button className="btn" style={{marginTop:12}} disabled={busy} onClick={run}>{busy ? "Comparing…" : "⚖ Compare executions"}</button>
        </div>

        {cmp?.error && <div className="card"><span className="tag red">{cmp.error}</span></div>}
        {cmp && !cmp.error && (
          <div className="card">
            <div style={{display:"flex", gap:12, alignItems:"center", flexWrap:"wrap", marginBottom:10}}>
              <h3 style={{margin:0}}>Divergence analysis</h3>
              <span className="tag red">{cmp.divergence_count} dimension(s) diverged</span>
              {cmp.behavioural_pivot && <span className="tag blue">◆ pivot: {cmp.behavioural_pivot.span} ({cmp.behavioural_pivot.divergence})</span>}
              <div style={{flex:1}} />
              <button className="btn secondary" onClick={() => navigate(`/recognition?trace=${obsId}`)}>Open observed in Recognition Engine →</button>
            </div>
            <div style={{overflowX:"auto"}}>
              <table className="cmp-table">
                <thead><tr><th>Dimension</th><th>Baseline execution</th><th>Observed execution</th><th>Divergence</th></tr></thead>
                <tbody>
                  {cmp.rows.map((r,i) => (
                    <tr key={i} className={r.diverged ? "diverged" : ""}>
                      <td><b>{r.dimension}</b></td>
                      <td className="mono muted">{JSON.stringify(r.baseline).slice(0,110)}</td>
                      <td className="mono">{JSON.stringify(r.observed).slice(0,110)}</td>
                      <td>{r.diverged ? <span className="tag red">{r.divergence_type}</span> : <span className="muted">— aligned —</span>}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </div>
    </>
  );
}
