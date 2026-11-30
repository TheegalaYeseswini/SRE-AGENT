import { useEffect, useMemo, useState } from "react";
import { createRoot } from "react-dom/client";
import {
  CartesianGrid,
  Line,
  LineChart,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { type Incident, type Telemetry, decideIncident, getTelemetry, listIncidents } from "./api";
import "./style.css";

function App() {
  const [incidents, setIncidents] = useState<Incident[]>([]);
  const [telemetry, setTelemetry] = useState<Telemetry[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    const controller = new AbortController();
    const refresh = async () => {
      try {
        const [items, sample] = await Promise.all([
          listIncidents(controller.signal),
          getTelemetry(controller.signal),
        ]);
        setIncidents(items);
        setTelemetry((current) => [...current, sample].slice(-20));
        setSelectedId((current) => current ?? items[0]?.id ?? null);
        setError("");
      } catch (caught) {
        const requestError = caught as Error;
        if (requestError.name !== "AbortError") setError(requestError.message);
      }
    };
    void refresh();
    const timer = window.setInterval(() => void refresh(), 3000);
    return () => {
      controller.abort();
      window.clearInterval(timer);
    };
  }, []);

  const selected = useMemo(
    () => incidents.find((incident) => incident.id === selectedId) ?? null,
    [incidents, selectedId],
  );

  async function decide(id: string, decision: "approve" | "reject") {
    try {
      await decideIncident(id, decision);
      setError("");
      const items = await listIncidents();
      setIncidents(items);
    } catch (caught) {
      setError((caught as Error).message);
    }
  }

  return (
    <main>
      <header>
        <h1>Incident review</h1>
        <p>Incident details and telemetry are read from the agent API every 3 seconds.</p>
      </header>
      {error && <p role="alert">{error}</p>}

      <section aria-labelledby="incident-list-title">
        <h2 id="incident-list-title">Incidents</h2>
        {incidents.length === 0 ? (
          <p>No incidents have been recorded.</p>
        ) : (
          <table>
            <thead>
              <tr>
                <th>Service</th><th>Cause</th><th>Status</th><th>Created</th><th>Decision</th>
              </tr>
            </thead>
            <tbody>
              {incidents.map((incident) => (
                <tr key={incident.id} aria-selected={incident.id === selectedId}>
                  <td>
                    <button className="link-button" onClick={() => setSelectedId(incident.id)}>
                      {incident.service}
                    </button>
                  </td>
                  <td>{incident.root_cause ?? "Pending diagnosis"}</td>
                  <td>{incident.status}</td>
                  <td>{new Date(incident.created_at).toLocaleString()}</td>
                  <td>
                    {incident.status === "Diagnosed" ? (
                      <>
                        <button onClick={() => void decide(incident.id, "approve")}>Approve</button>
                        <button onClick={() => void decide(incident.id, "reject")}>Reject</button>
                      </>
                    ) : "—"}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </section>

      <section aria-labelledby="incident-detail-title">
        <h2 id="incident-detail-title">Incident detail</h2>
        {selected ? (
          <article>
            <p><strong>{selected.service}</strong> · {selected.status} · {selected.root_cause ?? "Undiagnosed"}</p>
            <h3>Diagnosis evidence</h3>
            {selected.diagnosis?.evidence.length ? (
              <ul>{selected.diagnosis.evidence.map((item, index) => <li key={`${index}-${item}`}>{item}</li>)}</ul>
            ) : <p>No diagnosis evidence is available.</p>}
            <h3>Remediation recommendation</h3>
            {selected.recommendation ? (
              <p>
                {selected.recommendation.action} · predicted success {selected.recommendation.predicted_success.toFixed(2)}
              </p>
            ) : <p>No recommendation is available.</p>}
          </article>
        ) : <p>Select an incident to inspect its details.</p>}
      </section>

      <section aria-labelledby="telemetry-title">
        <h2 id="telemetry-title">API telemetry</h2>
        <p>Rolling request rate, p95 latency, and HTTP 5xx rate from the authenticated telemetry API.</p>
        <div className="chart" role="img" aria-label="API telemetry time series chart">
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={telemetry}>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis dataKey="observed_at" tickFormatter={(value: string) => new Date(value).toLocaleTimeString()} />
              <YAxis />
              <Tooltip labelFormatter={(value) => new Date(String(value)).toLocaleString()} />
              <Legend />
              <Line type="monotone" dataKey="request_rate_per_second" name="Requests/s" stroke="#2563eb" dot={false} />
              <Line type="monotone" dataKey="p95_latency_seconds" name="p95 latency (s)" stroke="#d97706" dot={false} />
              <Line type="monotone" dataKey="http_5xx_per_second" name="HTTP 5xx/s" stroke="#dc2626" dot={false} />
            </LineChart>
          </ResponsiveContainer>
        </div>
      </section>
    </main>
  );
}

createRoot(document.getElementById("root")!).render(<App />);
