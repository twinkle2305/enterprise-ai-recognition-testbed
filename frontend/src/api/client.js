// Thin API client. Stores JWT + optional impersonation header in localStorage.
const BASE = import.meta.env.VITE_API_BASE || "";

export function getToken() {
  return localStorage.getItem("token") || "";
}
export function getUser() {
  try { return JSON.parse(localStorage.getItem("user") || "null"); } catch { return null; }
}
export function getImpersonate() {
  return localStorage.getItem("impersonate") || "";
}
export function setImpersonate(v) {
  if (v) localStorage.setItem("impersonate", v); else localStorage.removeItem("impersonate");
}
export function logout() {
  localStorage.removeItem("token");
  localStorage.removeItem("user");
  localStorage.removeItem("impersonate");
}

function headers(extra = {}) {
  const h = { "Content-Type": "application/json", ...extra };
  const t = getToken();
  if (t) h["Authorization"] = `Bearer ${t}`;
  const imp = getImpersonate();
  if (imp) h["X-Impersonate-User"] = imp;
  return h;
}

export async function api(path, { method = "GET", body } = {}) {
  const res = await fetch(`${BASE}${path}`, {
    method,
    headers: headers(),
    body: body ? JSON.stringify(body) : undefined,
  });
  if (!res.ok) {
    const txt = await res.text();
    throw new Error(`${res.status}: ${txt}`);
  }
  return res.json();
}

export async function login(username, password) {
  const data = await api("/api/auth/login", { method: "POST", body: { username, password } });
  localStorage.setItem("token", data.access_token);
  localStorage.setItem("user", JSON.stringify(data.user));
  return data.user;
}

// SSE streaming chat
export async function streamChat(payload, onToken, onDone) {
  const res = await fetch("/api/chat/stream", {
    method: "POST",
    headers: headers(),
    body: JSON.stringify(payload),
  });
  // Surface failures instead of silently hanging on a non-SSE body.
  if (!res.ok) {
    const detail = await res.text().catch(() => "");
    if (res.status === 401) throw new Error("Session expired — please log out and log back in.");
    throw new Error(`Chat failed (${res.status}): ${detail.slice(0, 200)}`);
  }
  if (!res.body) throw new Error("No response stream from server.");
  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buf = "";
  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    buf += decoder.decode(value, { stream: true });
    const parts = buf.split("\n\n");
    buf = parts.pop();
    for (const p of parts) {
      const line = p.replace(/^data:\s*/, "").trim();
      if (!line) continue;
      const evt = JSON.parse(line);
      if (evt.type === "token") onToken(evt.text);
      else if (evt.type === "done") onDone(evt);
    }
  }
}
