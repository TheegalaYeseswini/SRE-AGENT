export type Incident = {
  id: string;
  service: string;
  status: string;
  root_cause?: string;
  created_at: string;
  diagnosis?: { confidence: number; evidence: string[] } | null;
  recommendation?: {
    action: string;
    parameters: Record<string, unknown>;
    predicted_success: number;
  } | null;
};

export type Telemetry = {
  observed_at: string;
  api_up: number;
  request_rate_per_second: number;
  p95_latency_seconds: number | null;
  http_5xx_per_second: number | null;
};

const apiBase = import.meta.env.VITE_API_BASE ?? "http://localhost:8000";
const demoToken = import.meta.env.VITE_API_TOKEN ?? "local-dev-token";

export async function listIncidents(signal?: AbortSignal): Promise<Incident[]> {
  const response = await fetch(`${apiBase}/incidents`, {
    signal,
    headers: { "x-demo-token": demoToken },
  });
  if (!response.ok) throw new Error(`Incident API returned ${response.status}`);
  return (await response.json()) as Incident[];
}

export async function getTelemetry(signal?: AbortSignal): Promise<Telemetry> {
  const response = await fetch(`${apiBase}/api/telemetry`, {
    signal,
    headers: { "x-demo-token": demoToken },
  });
  if (!response.ok) throw new Error(`Telemetry API returned ${response.status}`);
  return (await response.json()) as Telemetry;
}

export async function decideIncident(id: string, decision: "approve" | "reject"): Promise<void> {
  const response = await fetch(`${apiBase}/incidents/${encodeURIComponent(id)}/${decision}`, {
    method: "POST",
    headers: { "content-type": "application/json", "x-demo-token": demoToken },
    body: JSON.stringify(
      decision === "approve"
        ? { approved_by: "dashboard-operator" }
        : { rejected_by: "dashboard-operator", reason: "Rejected from incident dashboard" },
    ),
  });
  if (!response.ok) throw new Error(`Incident decision returned ${response.status}`);
}
