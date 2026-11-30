import { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import { type Incident, decideIncident, listIncidents } from "./api";
import "./style.css";

function App() {
  const [incidents, setIncidents] = useState<Incident[]>([]);
  const [error, setError] = useState("");

  useEffect(() => {
    const controller = new AbortController();
    const refresh = () => listIncidents(controller.signal).then(setIncidents).catch((e: Error) => {
      if (e.name !== "AbortError") setError(e.message);
    });
    void refresh();
    const timer = window.setInterval(() => void refresh(), 3000);
    return () => { controller.abort(); window.clearInterval(timer); };
  }, []);

  async function decide(id: string, decision: "approve" | "reject") {
    try { await decideIncident(id, decision); setError(""); }
    catch (e) { setError((e as Error).message); }
  }

  return <main>
    <h1>Incident review</h1>
    <p>Incident data comes from the agent API and refreshes every 3 seconds.</p>
    {error && <p role="alert">{error}</p>}
    <table><thead><tr><th>Service</th><th>Cause</th><th>Status</th><th>Created</th><th>Decision</th></tr></thead>
      <tbody>{incidents.map((incident) => <tr key={incident.id}>
        <td><a href={`#${encodeURIComponent(incident.id)}`}>{incident.service}</a></td>
        <td>{incident.root_cause ?? "Pending diagnosis"}</td><td>{incident.status}</td>
        <td>{new Date(incident.created_at).toLocaleString()}</td>
        <td><button onClick={() => void decide(incident.id, "approve")}>Approve</button>
          <button onClick={() => void decide(incident.id, "reject")}>Reject</button></td>
      </tr>)}</tbody></table>
  </main>;
}

createRoot(document.getElementById("root")!).render(<App />);
