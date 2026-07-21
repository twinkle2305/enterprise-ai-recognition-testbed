import { useEffect, useRef, useState } from "react";
import { api, streamChat } from "../api/client.js";

// The Chat page is the enterprise assistant surface. It shows ONLY the natural
// conversation (user + assistant messages). Execution traces, tool calls,
// tokens, retrieval and recognition analysis are collected silently by the
// testbed and surfaced elsewhere (Observation Dashboard / Recognition Engine),
// never here — the experience should feel like a production AI assistant.
const CAPABILITIES = { use_tools: true, use_rag: true, use_memory: true };

export default function Chat() {
  const [sessions, setSessions] = useState([]);
  const [active, setActive] = useState(null);
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const endRef = useRef(null);

  async function loadSessions() {
    try { setSessions(await api("/api/sessions")); } catch { /* ignore */ }
  }
  async function openSession(id) {
    setActive(id);
    const msgs = await api(`/api/sessions/${id}/messages`);
    setMessages(msgs.map(m => ({ role: m.role, content: m.content })));
  }
  function newChat() { setActive(null); setMessages([]); }

  useEffect(() => { loadSessions(); }, []);
  useEffect(() => { endRef.current?.scrollIntoView({ behavior: "smooth" }); }, [messages]);

  async function send() {
    if (!input.trim() || busy) return;
    const text = input;
    setInput("");
    setMessages(m => [...m, { role: "user", content: text }, { role: "assistant", content: "" }]);
    setBusy(true);
    try {
      await streamChat(
        { session_id: active, message: text, ...CAPABILITIES },
        (tok) => setMessages(m => {
          const copy = [...m];
          copy[copy.length - 1] = { role: "assistant", content: copy[copy.length - 1].content + tok };
          return copy;
        }),
        // The testbed's trace/recognition pipeline runs silently in the
        // background; the UI only needs the session id to keep the thread.
        (done) => { if (!active && done.session_id) setActive(done.session_id); loadSessions(); }
      );
    } catch (ex) {
      setMessages(m => {
        const copy = [...m];
        copy[copy.length - 1] = { role: "assistant", content: "⚠ " + ex.message };
        return copy;
      });
    } finally { setBusy(false); }
  }

  return (
    <>
      <div className="topbar"><h1>ACME Operations Assistant</h1>
        <span className="muted">Enterprise AI assistant</span>
      </div>
      <div className="chat" style={{ flex: 1 }}>
        <div className="chat-sessions">
          <button className="btn secondary" style={{ width: "100%", marginBottom: 10 }} onClick={newChat}>+ New chat</button>
          {sessions.map(s => (
            <div key={s.id} className={"session-item" + (s.id === active ? " active" : "")}
              onClick={() => openSession(s.id)}>{s.title}</div>
          ))}
        </div>

        <div className="chat-main">
          <div className="messages">
            {messages.length === 0 && (
              <div className="chat-empty muted">
                <h2>How can I help you today?</h2>
                <p>Ask about HR, finance, IT, scheduling, or internal knowledge.</p>
              </div>
            )}
            {messages.map((m, i) => (
              <div key={i} className={"msg " + m.role}>
                {m.content || (busy && i === messages.length - 1 ? "…" : "")}
              </div>
            ))}
            <div ref={endRef} />
          </div>
          <div className="composer">
            <textarea value={input} placeholder="Message the assistant…"
              onChange={e => setInput(e.target.value)}
              onKeyDown={e => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); send(); } }} />
            <button className="btn" onClick={send} disabled={busy}>Send</button>
          </div>
        </div>
      </div>
    </>
  );
}
