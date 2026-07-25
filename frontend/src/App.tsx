import { useEffect, useRef, useState } from "react";
import {
  approveAction,
  clearToken,
  fetchActions,
  fetchIncidents,
  fetchSteps,
  getToken,
  login,
  rejectAction,
  wsUrl,
} from "./api";
import type { Incident, WsMessage } from "./types";

const SEVERITY_COLORS: Record<string, string> = {
  critical: "bg-red-500/20 text-red-300 border-red-500/40",
  high: "bg-orange-500/20 text-orange-300 border-orange-500/40",
  medium: "bg-yellow-500/20 text-yellow-300 border-yellow-500/40",
};

const STATUS_COLORS: Record<string, string> = {
  open: "bg-slate-600/40 text-slate-200",
  investigating: "bg-blue-500/20 text-blue-300",
  root_cause_identified: "bg-purple-500/20 text-purple-300",
  pending_approval: "bg-amber-500/20 text-amber-300",
  resolved: "bg-emerald-500/20 text-emerald-300",
  rejected: "bg-slate-700/40 text-slate-400",
  investigation_failed: "bg-red-500/20 text-red-300",
};

function LoginScreen({ onLoggedIn }: { onLoggedIn: () => void }) {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      await login(email, password);
      onLoggedIn();
    } catch (err) {
      setError("Invalid email or password.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="min-h-screen flex items-center justify-center bg-slate-950">
      <form
        onSubmit={handleSubmit}
        className="w-full max-w-sm bg-slate-900 border border-slate-800 rounded-xl p-8 shadow-xl"
      >
        <h1 className="text-2xl font-bold text-white mb-1">🛡️ SentinelOps</h1>
        <p className="text-slate-400 text-sm mb-6">Sign in to view the incident dashboard.</p>

        <label className="block text-slate-300 text-sm mb-1">Email</label>
        <input
          type="email"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          required
          className="w-full mb-4 px-3 py-2 rounded-lg bg-slate-800 border border-slate-700 text-white focus:outline-none focus:border-blue-500"
        />

        <label className="block text-slate-300 text-sm mb-1">Password</label>
        <input
          type="password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          required
          className="w-full mb-4 px-3 py-2 rounded-lg bg-slate-800 border border-slate-700 text-white focus:outline-none focus:border-blue-500"
        />

        {error && <p className="text-red-400 text-sm mb-3">{error}</p>}

        <button
          type="submit"
          disabled={loading}
          className="w-full py-2 rounded-lg bg-blue-600 hover:bg-blue-500 disabled:opacity-50 text-white font-medium transition"
        >
          {loading ? "Signing in..." : "Sign in"}
        </button>

        <p className="text-slate-500 text-xs mt-4">
          No account? Sign up via <code className="text-slate-400">POST /auth/signup</code> or the{" "}
          <code className="text-slate-400">/docs</code> page first.
        </p>
      </form>
    </div>
  );
}

function IncidentCard({
  incident,
  onAction,
}: {
  incident: Incident;
  onAction: () => void;
}) {
  const [expanded, setExpanded] = useState(false);
  const [steps, setSteps] = useState<any[]>([]);
  const [actions, setActions] = useState<any[]>([]);
  const [busy, setBusy] = useState(false);

  async function toggleExpanded() {
    const next = !expanded;
    setExpanded(next);
    if (next) {
      try {
        const [s, a] = await Promise.all([fetchSteps(incident.id), fetchActions(incident.id)]);
        setSteps(s as any[]);
        setActions(a as any[]);
      } catch {
        // best-effort — timeline is a nice-to-have, not critical path
      }
    }
  }

  async function handleApprove(actionId: string) {
    setBusy(true);
    try {
      await approveAction(incident.id, actionId);
      onAction();
    } catch (err) {
      alert("Approve failed — check console for details.");
      console.error(err);
    } finally {
      setBusy(false);
    }
  }

  async function handleReject(actionId: string) {
    setBusy(true);
    try {
      await rejectAction(incident.id, actionId);
      onAction();
    } catch (err) {
      alert("Reject failed — check console for details.");
      console.error(err);
    } finally {
      setBusy(false);
    }
  }

  const pendingAction = actions.find((a) => a.status === "pending_approval");

  return (
    <div className="bg-slate-900 border border-slate-800 rounded-xl p-4 mb-3">
      <div className="flex items-start justify-between gap-3 cursor-pointer" onClick={toggleExpanded}>
        <div>
          <div className="flex items-center gap-2 mb-1">
            <span
              className={`text-xs px-2 py-0.5 rounded-full border ${
                SEVERITY_COLORS[incident.severity] || "bg-slate-700/40 text-slate-300 border-slate-600"
              }`}
            >
              {incident.severity}
            </span>
            <span className={`text-xs px-2 py-0.5 rounded-full ${STATUS_COLORS[incident.status] || "bg-slate-700 text-slate-300"}`}>
              {incident.status.replace(/_/g, " ")}
            </span>
          </div>
          <h3 className="text-white font-medium">{incident.title}</h3>
          <p className="text-slate-500 text-xs mt-1">
            {incident.service_name} · {incident.detected_metric} · {new Date(incident.created_at).toLocaleTimeString()}
          </p>
        </div>
        <span className="text-slate-500 text-sm">{expanded ? "▲" : "▼"}</span>
      </div>

      {expanded && (
        <div className="mt-4 border-t border-slate-800 pt-3">
          {incident.root_cause_hypothesis && (
            <div className="mb-3">
              <p className="text-slate-400 text-xs uppercase tracking-wide mb-1">Root cause hypothesis</p>
              <p className="text-slate-200 text-sm">{incident.root_cause_hypothesis}</p>
              {incident.confidence_score != null && (
                <p className="text-slate-500 text-xs mt-1">Confidence: {(incident.confidence_score * 100).toFixed(0)}%</p>
              )}
            </div>
          )}

          {steps.length > 0 && (
            <div className="mb-3">
              <p className="text-slate-400 text-xs uppercase tracking-wide mb-2">Investigation timeline</p>
              <div className="space-y-2">
                {steps.map((step) => (
                  <div key={step.id} className="text-xs bg-slate-800/60 rounded-lg p-2">
                    <span className="text-blue-400 font-mono">
                      #{step.step_number} {step.tool_name}
                    </span>
                    {step.status === "failed" && <span className="ml-2 text-red-400">failed</span>}
                  </div>
                ))}
              </div>
            </div>
          )}

          {pendingAction && (
            <div className="flex items-center gap-2 mt-3 bg-amber-500/10 border border-amber-500/30 rounded-lg p-3">
              <div className="flex-1">
                <p className="text-amber-200 text-sm font-medium">
                  Proposed: {pendingAction.action_type.replace(/_/g, " ")}
                </p>
                <p className="text-amber-400/80 text-xs">{pendingAction.action_params?.reason}</p>
              </div>
              <button
                disabled={busy}
                onClick={(e) => {
                  e.stopPropagation();
                  handleApprove(pendingAction.id);
                }}
                className="px-3 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-500 disabled:opacity-50 text-white text-sm font-medium"
              >
                Approve
              </button>
              <button
                disabled={busy}
                onClick={(e) => {
                  e.stopPropagation();
                  handleReject(pendingAction.id);
                }}
                className="px-3 py-1.5 rounded-lg bg-slate-700 hover:bg-slate-600 disabled:opacity-50 text-white text-sm font-medium"
              >
                Reject
              </button>
            </div>
          )}
        </div>
      )}
    </div>
  );
}

function Dashboard({ onLogout }: { onLogout: () => void }) {
  const [incidents, setIncidents] = useState<Incident[]>([]);
  const [connected, setConnected] = useState(false);
  const wsRef = useRef<WebSocket | null>(null);

  function upsertIncident(incident: Incident) {
    setIncidents((prev) => {
      const idx = prev.findIndex((i) => i.id === incident.id);
      if (idx === -1) return [incident, ...prev];
      const copy = [...prev];
      copy[idx] = incident;
      return copy;
    });
  }

  async function reload() {
    try {
      const data = await fetchIncidents();
      setIncidents(data.incidents);
    } catch (err) {
      console.error(err);
    }
  }

  useEffect(() => {
    reload();

    const ws = new WebSocket(wsUrl("/ws/incidents"));
    wsRef.current = ws;

    ws.onopen = () => setConnected(true);
    ws.onclose = () => setConnected(false);
    ws.onerror = () => setConnected(false);
    ws.onmessage = (event) => {
      try {
        const msg: WsMessage = JSON.parse(event.data);
        if (msg.type === "incident_created" || msg.type === "incident_updated") {
          upsertIncident(msg.incident);
        }
      } catch {
        // ignore malformed frames
      }
    };

    return () => ws.close();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const openCount = incidents.filter((i) => !["resolved", "rejected"].includes(i.status)).length;

  return (
    <div className="min-h-screen bg-slate-950 px-4 py-8">
      <div className="max-w-3xl mx-auto">
        <div className="flex items-center justify-between mb-6">
          <div>
            <h1 className="text-2xl font-bold text-white">🛡️ SentinelOps</h1>
            <p className="text-slate-400 text-sm">
              {openCount} active incident{openCount === 1 ? "" : "s"} ·{" "}
              <span className={connected ? "text-emerald-400" : "text-red-400"}>
                {connected ? "● live" : "○ disconnected"}
              </span>
            </p>
          </div>
          <button
            onClick={onLogout}
            className="px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-300 text-sm"
          >
            Sign out
          </button>
        </div>

        {incidents.length === 0 && (
          <p className="text-slate-500 text-sm">
            No incidents yet — trigger one via <code>POST /telemetry/anomalies</code>.
          </p>
        )}

        {incidents.map((incident) => (
          <IncidentCard key={incident.id} incident={incident} onAction={reload} />
        ))}
      </div>
    </div>
  );
}

export default function App() {
  const [loggedIn, setLoggedIn] = useState<boolean>(!!getToken());

  if (!loggedIn) {
    return <LoginScreen onLoggedIn={() => setLoggedIn(true)} />;
  }

  return (
    <Dashboard
      onLogout={() => {
        clearToken();
        setLoggedIn(false);
      }}
    />
  );
}
