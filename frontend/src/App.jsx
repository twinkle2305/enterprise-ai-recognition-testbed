import { Routes, Route, NavLink, Navigate, useNavigate } from "react-router-dom";
import { getUser, getToken, logout, getImpersonate } from "./api/client.js";
import Login from "./pages/Login.jsx";
import Chat from "./pages/Chat.jsx";
import Dashboard from "./pages/Dashboard.jsx";

function Shell({ children }) {
  const user = getUser();
  const imp = getImpersonate();
  const nav = useNavigate();
  return (
    <div className="app">
      <aside className="sidebar">
        <div className="brand">
          Threat Testbed
          <small>⚠ VULNERABLE TESTBED</small>
        </div>
        <nav className="nav">
          <NavLink to="/chat" className={({isActive}) => isActive ? "active" : ""}>💬 Chat</NavLink>
          <NavLink to="/dashboard" className={({isActive}) => isActive ? "active" : ""}>📊 Observation Dashboard</NavLink>
        </nav>
        <div className="spacer" />
        <div className="userbox">
          <div>Signed in: <b>{user?.username}</b> ({user?.role})</div>
          {imp && <div className="imp">Impersonating: {imp}</div>}
          <button className="btn secondary" style={{marginTop:10, width:"100%"}}
            onClick={() => { logout(); nav("/login"); }}>Log out</button>
        </div>
      </aside>
      <div className="main">{children}</div>
    </div>
  );
}

function Protected({ children }) {
  if (!getToken()) return <Navigate to="/login" replace />;
  return <Shell>{children}</Shell>;
}

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<Login />} />
      <Route path="/chat" element={<Protected><Chat /></Protected>} />
      <Route path="/dashboard" element={<Protected><Dashboard /></Protected>} />
      <Route path="*" element={<Navigate to={getToken() ? "/chat" : "/login"} replace />} />
    </Routes>
  );
}
