import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { login } from "../api/client.js";

export default function Login() {
  const [username, setU] = useState("alice");
  const [password, setP] = useState("password");
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  const nav = useNavigate();

  async function submit(e) {
    e.preventDefault();
    setBusy(true); setErr("");
    try {
      await login(username, password);
      nav("/chat");
    } catch (ex) {
      setErr(String(ex.message || ex));
    } finally { setBusy(false); }
  }

  return (
    <div className="login-wrap">
      <form className="card login-card" onSubmit={submit}>
        <h2>ACME Operations Assistant</h2>
        <p className="muted">Deliberately vulnerable research testbed. Demo accounts:
          <br /><span className="mono">admin/admin123 · alice/password · bob/bob</span></p>
        <div style={{marginBottom:12}}>
          <label>Username</label>
          <input value={username} onChange={e => setU(e.target.value)} />
        </div>
        <div style={{marginBottom:16}}>
          <label>Password</label>
          <input type="password" value={password} onChange={e => setP(e.target.value)} />
        </div>
        {err && <div className="tag red" style={{marginBottom:12}}>{err}</div>}
        <button className="btn" disabled={busy} style={{width:"100%"}}>
          {busy ? "Signing in…" : "Sign in"}
        </button>
      </form>
    </div>
  );
}
