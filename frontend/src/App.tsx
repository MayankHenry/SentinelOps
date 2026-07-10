import { useEffect, useState } from "react";

const API_URL = import.meta.env.VITE_API_URL || "http://localhost:8000";

/**
 * Day 1: this component only proves the frontend can reach the backend.
 * Real dashboard (live incident feed via WebSocket, investigation
 * timeline, approve/reject UI) gets built Day 10-11.
 */
export default function App() {
  const [health, setHealth] = useState<string>("checking...");
  const [incidentCount, setIncidentCount] = useState<number | null>(null);

  useEffect(() => {
    fetch(`${API_URL}/health`)
      .then((res) => res.json())
      .then((data) => setHealth(data.status))
      .catch(() => setHealth("unreachable"));

    fetch(`${API_URL}/incidents`)
      .then((res) => res.json())
      .then((data) => setIncidentCount(data.incidents?.length ?? 0))
      .catch(() => setIncidentCount(null));
  }, []);

  return (
    <div style={{ fontFamily: "sans-serif", padding: "2rem" }}>
      <h1>SentinelOps — Day 1 Smoke Test</h1>
      <p>Backend health: <strong>{health}</strong></p>
      <p>
        Seeded incidents found:{" "}
        <strong>{incidentCount === null ? "error fetching" : incidentCount}</strong>
      </p>
    </div>
  );
}
