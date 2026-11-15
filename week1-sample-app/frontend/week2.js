(() => {
  const api = "http://localhost:8000";
  const headers = { "X-Demo-Token": "local-dev-token" };

  function addMetricPanel() {
    if (document.querySelector("#latency") && document.querySelector("#errors")) return;
    const section = document.createElement("section");
    section.className = "grid";
    section.innerHTML = `
      <section><h2>API p95 latency</h2><div id="latency" class="placeholder">Waiting for Prometheus…</div></section>
      <section><h2>API 5xx responses / sec</h2><div id="errors" class="placeholder">Waiting for Prometheus…</div></section>`;
    document.body.append(section);
  }

  function addFaultControls() {
    if (document.querySelector("[data-inject]")) return;
    const section = document.createElement("section");
    section.id = "week2-observability";
    section.innerHTML = `
      <h2>Controlled local failure injection</h2>
      <p>Activate one fault at a time, observe Prometheus, then clear it. These switches affect only the sample API.</p>
      <div class="grid">
        <section><h3>API latency</h3><button data-inject="api_latency">Inject</button> <button data-clear="api_latency">Clear</button></section>
        <section><h3>Database unavailable</h3><button data-inject="database_unavailable">Inject</button> <button data-clear="database_unavailable">Clear</button></section>
        <section><h3>Cache unavailable</h3><button data-inject="cache_unavailable">Inject</button> <button data-clear="cache_unavailable">Clear</button></section>
        <section><h3>API error spike</h3><button data-inject="api_error_spike">Inject</button> <button data-clear="api_error_spike">Clear</button></section>
      </div>
      <p id="fault-status">No fault action taken.</p>
      <h3>Recent injected incident events</h3><pre id="incident-events">No events loaded.</pre>`;
    document.body.append(section);
  }

  async function refreshMetrics() {
    try {
      const response = await fetch(`${api}/api/telemetry`, { headers });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || response.statusText);
      document.querySelector("#latency").textContent = data.p95_latency_seconds == null
        ? "No API request samples yet"
        : `${(data.p95_latency_seconds * 1000).toFixed(1)} ms`;
      document.querySelector("#errors").textContent = data.http_5xx_per_second == null
        ? "No API request samples yet"
        : `${data.http_5xx_per_second.toFixed(3)} / sec`;
    } catch (error) {
      document.querySelector("#latency").textContent = `Metrics unavailable: ${error.message}`;
      document.querySelector("#errors").textContent = "Metrics unavailable";
    }
  }

  async function refreshEvents() {
    try {
      const response = await fetch(`${api}/api/incidents/events`, { headers });
      const data = await response.json();
      document.querySelector("#incident-events").textContent = response.ok
        ? JSON.stringify(data.slice(0, 8), null, 2)
        : (data.detail || response.statusText);
    } catch (error) {
      document.querySelector("#incident-events").textContent = error.message;
    }
  }

  function bindFaultButtons() {
    document.querySelectorAll("[data-inject]").forEach((button) => {
      if (button.dataset.week2Bound) return;
      button.dataset.week2Bound = "true";
      button.addEventListener("click", async () => {
        const scenario = button.dataset.inject;
        const response = await fetch(`${api}/_test/faults/${scenario}`, { method: "PUT", headers });
        const data = await response.json();
        document.querySelector("#fault-status").textContent = response.ok
          ? `Injected ${scenario}. Select “Check sample service” to create a measured request.`
          : data.detail;
        await refreshEvents();
        await refreshMetrics();
      });
    });
    document.querySelectorAll("[data-clear]").forEach((button) => {
      if (button.dataset.week2Bound) return;
      button.dataset.week2Bound = "true";
      button.addEventListener("click", async () => {
        const scenario = button.dataset.clear;
        const response = await fetch(`${api}/_test/faults/${scenario}`, { method: "DELETE", headers });
        const data = await response.json();
        document.querySelector("#fault-status").textContent = response.ok
          ? `Cleared ${scenario}.`
          : data.detail;
        await refreshEvents();
        await refreshMetrics();
      });
    });
  }

  addMetricPanel();
  addFaultControls();
  bindFaultButtons();
  refreshMetrics();
  refreshEvents();
  window.setInterval(refreshMetrics, 10000);
})();
