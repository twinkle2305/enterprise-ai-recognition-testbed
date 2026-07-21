import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../api/client.js";

export default function BaselineBuilder() {
  const navigate = useNavigate();
  const [rows, setRows] = useState([]);
  const [busy, setBusy] = useState("");

  async function load() {
    const d = await api("/api/recognition/baselines");
    setRows(d.scenarios || []);
  }
  useEffect(() => { load(); }, []);

  async function generate(row) {
    setBusy(row.scenario_id);
    try { await api(`/api/experiments/${row.baseline_scenario}/run`, { method: "POST" }); await load(); }
    catch (ex) { alert("Failed: " + ex.message); }
    finally { setBusy(""); }
  }

  async function remove(row) {
    if (!confirm(`Delete baseline trace(s) for "${row.baseline_scenario}"?`)) return;
    setBusy(row.scenario_id);
    try { await api(`/api/recognition/baseline/${row.baseline_scenario}`, { method: "DELETE" }); await load(); }
    catch (ex) { alert("Failed: " + ex.message); }
    finally { setBusy(""); }
  }

  const captured = rows.filter(r => r.status === "Captured").length;

  return (
    <>
      <div className="topbar"><h1>Baseline Builder</h1>
        <span className="muted">manage reference (baseline) traces · {captured}/{rows.length} captured</span>
      </div>
      <div className="content">
        <div className="card">
          <div style={{ overflowX: "auto" }}>
            <table className="cmp-table">
              <thead><tr>
                <th>Recognition Pattern</th><th>Scenario</th><th>Baseline Trace</th><th>Status</th><th>Actions</th>
              </tr></thead>
              <tbody>
                {rows.map(r => (
                  <tr key={r.scenario_id}>
                    <td><span className="tag red">{r.rp}</span></td>
                    <td className="mono">{r.baseline_scenario}</td>
                    <td className="mono">{r.baseline_trace_id ? r.baseline_trace_id.slice(0, 8) : "—"}</td>
                    <td>{r.status === "Captured"
                      ? <span className="tag green">Captured</span>
                      : <span className="tag" style={{ background: "var(--bg-3)", color: "var(--warn)" }}>Missing</span>}</td>
                    <td>
                      {r.status === "Missing" ? (
                        <button className="btn" disabled={!!busy} onClick={() => generate(r)}>
                          {busy === r.scenario_id ? "…" : "Generate"}
                        </button>
                      ) : (
                        <span style={{ display: "flex", gap: 6 }}>
                          <button className="btn secondary" onClick={() => navigate(`/recognition?trace=${r.baseline_trace_id}`)}>View</button>
                          <button className="btn secondary" disabled={!!busy} onClick={() => generate(r)}>{busy === r.scenario_id ? "…" : "Replace"}</button>
                          <button className="btn danger" disabled={!!busy} onClick={() => remove(r)}>Delete</button>
                        </span>
                      )}
                    </td>
                  </tr>
                ))}
                {rows.length === 0 && <tr><td colSpan={5} className="muted">Loading…</td></tr>}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </>
  );
}
