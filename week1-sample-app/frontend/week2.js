(() => {
  if (window.__sreAgentControllerInitialized) return;
  window.__sreAgentControllerInitialized = true;

  const isLocalCompose =
    ["localhost", "127.0.0.1"].includes(window.location.hostname) &&
    window.location.port === "8080";
  const api = isLocalCompose ? "http://localhost:8000" : "";
  const headers = {
    "X-Demo-Token": "local-dev-token",
    "Content-Type": "application/json",
  };

  let currentRemediationId = null;

  function setPipelineStage(stage) {
    const stages = ["detect", "diagnose", "remediate", "verify"];
    const idx = stages.indexOf(stage);
    stages.forEach((s, i) => {
      const el = document.querySelector(`#pipe-${s}`);
      if (!el) return;
      el.classList.remove("active", "done");
      if (i < idx) el.classList.add("done");
      else if (i === idx) el.classList.add("active");
    });
  }

  async function refreshTelemetry() {
    try {
      const response = await fetch(`${api}/api/telemetry`, { headers });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || response.statusText);

      document.querySelector("#latency").textContent =
        data.p95_latency_seconds == null
          ? "No samples yet"
          : `${(data.p95_latency_seconds * 1000).toFixed(1)} ms`;
      document.querySelector("#errors").textContent =
        data.http_5xx_per_second == null
          ? "0.000 / sec"
          : `${data.http_5xx_per_second.toFixed(3)} / sec`;
    } catch (error) {
      document.querySelector("#latency").textContent = "Unavailable";
      document.querySelector("#errors").textContent = "Unavailable";
    }
  }

  async function checkService() {
    const healthEl = document.querySelector("#health");
    const depsEl = document.querySelector("#dependencies");
    healthEl.textContent = "Checking…";
    try {
      const healthResponse = await fetch(`${api}/health`);
      const healthBody = await healthResponse.json();
      if (healthResponse.ok) {
        healthEl.innerHTML = `<span class="badge ok">HEALTHY</span>`;
        depsEl.textContent = `Database: ${healthBody.database} · Cache: ${healthBody.cache}`;
      } else {
        healthEl.innerHTML = `<span class="badge err">DEGRADED (503)</span>`;
        depsEl.textContent = healthBody.detail || "Dependency check failed";
        setPipelineStage("detect");
      }
      await fetch(`${api}/api/summary`, { headers }).catch(() => {});
    } catch (error) {
      healthEl.innerHTML = `<span class="badge err">ERROR</span>`;
    }
    await refreshTelemetry();
    await refreshLogs();
  }

  function renderDiagnosisCard(diag, provider, extractedFeatures) {
    const pct = Math.round((diag.confidence || 0) * 100);
    const refsHtml = (diag.evidence_refs || [])
      .map((r) => `<span class="badge">${r}</span>`)
      .join("");
    const altHtml = (diag.alternative_hypotheses || [])
      .map((h) => `<li>${h}</li>`)
      .join("");
    const limHtml = (diag.limitations || [])
      .map((l) => `<li>${l}</li>`)
      .join("");

    document.querySelector("#diagnosis-card").innerHTML = `
      <div>
        <span class="badge">${diag.diagnosis_id}</span>
        <span class="badge">${provider || "evidence-grounded"}</span>
      </div>
      <h3>Root Cause Component: <code>${diag.root_cause.component.toUpperCase()}</code></h3>
      <p><strong>Summary:</strong> ${diag.summary}</p>
      <p><strong>Mechanism:</strong> ${diag.root_cause.cause}</p>
      <div>
        <strong>Diagnosis Confidence: ${pct}%</strong>
        <div class="conf-bar-wrap"><div class="conf-bar-fill" style="width: ${pct}%"></div></div>
      </div>
      <div><strong>Cited Evidence IDs:</strong> ${refsHtml}</div>
      <h3>Alternative Hypotheses</h3>
      <ul>${altHtml}</ul>
      <h3>Limitations</h3>
      <ul>${limHtml}</ul>
    `;
    if (extractedFeatures) {
      document.querySelector("#feature-vector").textContent = JSON.stringify(extractedFeatures, null, 2);
    }
  }

  async function runDiagnosis() {
    setPipelineStage("diagnose");
    const cardEl = document.querySelector("#diagnosis-card");
    cardEl.innerHTML = `<p class="muted">Running AI diagnosis against live Prometheus + Loki evidence…</p>`;
    try {
      const response = await fetch(`${api}/api/diagnose`, {
        method: "POST",
        headers,
        body: JSON.stringify({ use_live_llm: true }),
      });
      const payload = await response.json();
      if (!response.ok) throw new Error(payload.detail || response.statusText);
      renderDiagnosisCard(payload.diagnosis, payload.provider, payload.extracted_features);
      await refreshWeek3Evaluation();
      await refreshTimeline();
    } catch (error) {
      cardEl.innerHTML = `<p class="muted">Diagnosis failed: ${error.message}</p>`;
    }
  }

  function renderCandidatesTable(remediationId, candidates, recommendedActionId) {
    currentRemediationId = remediationId;
    const tbody = document.querySelector("#candidates-tbody");
    tbody.innerHTML = candidates.map((c) => {
      const isRec = c.action_id === recommendedActionId;
      const riskBadge = c.risk_level === "R0" ? "ok" : c.risk_level === "R3" ? "err" : "warn";
      const gateText = c.safety_gate.gate_decision;
      const probPct = c.predicted_success_probability != null
        ? `${(c.predicted_success_probability * 100).toFixed(1)}%`
        : "0.0% (Blocked)";
      const mttrText = c.predicted_mttr_seconds != null ? `${c.predicted_mttr_seconds} s` : "—";

      let btnHtml = "";
      if (!c.safety_gate.allowed) {
        btnHtml = `<button class="sm danger" data-exec-action="${c.action_id}">Test R3 Gate Block</button>`;
      } else {
        btnHtml = `<button class="sm ${isRec ? "accent" : "secondary"}" data-exec-action="${c.action_id}">
          ${isRec ? "★ Approve & Execute (Recommended)" : "Approve & Execute"}
        </button>`;
      }

      return `
        <tr style="${isRec ? "background:#f0fdf4;" : ""}">
          <td>
            <strong><code>${c.action_id}</code></strong>
            ${isRec ? `<span class="badge ok">ML Top Pick</span>` : ""}
            <div class="muted">${c.expected_outcome}</div>
          </td>
          <td><code>${c.target_component}</code><div class="muted">${c.namespace}</div></td>
          <td><span class="badge ${riskBadge}">${c.risk_level}</span><div class="muted">${gateText}</div></td>
          <td>#${c.naive_rank}</td>
          <td><strong>${probPct}</strong></td>
          <td>${mttrText}</td>
          <td>${btnHtml}</td>
        </tr>
      `;
    }).join("");

    tbody.querySelectorAll("[data-exec-action]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const actionId = btn.dataset.execAction;
        await executeCandidateAction(remediationId, actionId);
      });
    });
  }

  async function proposeRemediation() {
    setPipelineStage("remediate");
    document.querySelector("#fault-status").textContent =
      "Running Week 3 Diagnosis -> Generating 4 Week 4 Candidate Tools -> Scoring with Week 5 ML Predictor…";
    try {
      const response = await fetch(`${api}/api/remediation/propose`, {
        method: "POST",
        headers,
        body: JSON.stringify({ policy_mode: document.querySelector("#policy-mode").value, use_live_llm: true }),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || response.statusText);

      renderDiagnosisCard(data.diagnosis, data.model_version, data.extracted_features);
      renderCandidatesTable(data.remediation_id, data.candidates, data.recommended_action.action_id);
      document.querySelector("#fault-status").textContent =
        `Proposed 4 candidates using ${data.policy_mode} (remediation_id: ${data.remediation_id}). Recommendation: ${data.recommended_action.action_id} (${(data.recommended_action.predicted_success_probability * 100).toFixed(1)}% predicted success). Click “Approve & Execute” below!`;
      await refreshWeek45Evaluation();
      await refreshWeek67Evaluation();
      await refreshTimeline();
    } catch (error) {
      document.querySelector("#fault-status").textContent = `Proposal failed: ${error.message}`;
    }
  }

  async function executeCandidateAction(remediationId, actionId) {
    setPipelineStage("verify");
    const verSummary = document.querySelector("#verification-summary");
    verSummary.textContent = `Executing ${actionId} through R0–R3 Safety Gate and running 20 real HTTP verification probes…`;
    try {
      const response = await fetch(`${api}/api/remediation/execute`, {
        method: "POST",
        headers,
        body: JSON.stringify({
          remediation_id: remediationId,
          action_id: actionId,
          approve_human_gate: true,
          actor: "operator-k",
        }),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || response.statusText);

      if (data.execution_status === "blocked_by_safety_gate") {
        verSummary.innerHTML = `<span class="badge err">BLOCKED BY R3 SAFETY GATE</span> Action <code>${actionId}</code> (${data.safety_gate.risk_level}) was blocked: ${data.safety_gate.reason}`;
      } else if (data.verification) {
        const v = data.verification;
        const badge = v.verification_passed ? "ok" : "err";
        verSummary.innerHTML = `
          <span class="badge ${badge}">${data.outcome_status.toUpperCase()}</span>
          Executed <code>${actionId}</code> (${data.risk_level}) ·
          Probes passed: <strong>${v.successful_requests}/${v.synthetic_requests_run}</strong> ·
          p95 Latency: <strong>${(v.measured_p95_latency_seconds * 1000).toFixed(1)} ms</strong> ·
          5xx Rate: <strong>${(v.error_rate_ratio * 100).toFixed(1)}%</strong> ·
          Actual MTTR: <strong>${data.actual_mttr_seconds != null ? data.actual_mttr_seconds + " s" : "N/A (Failed)"}</strong>
          (Predicted MTTR: ${data.predicted_mttr_seconds != null ? data.predicted_mttr_seconds + " s" : "—"})
        `;
      }
      await checkService();
      await refreshWeek45Evaluation();
      await refreshWeek67Evaluation();
      await refreshWeek3Evaluation();
      await refreshTimeline();
    } catch (error) {
      verSummary.textContent = `Execution failed: ${error.message}`;
    }
  }

  async function runWeek45Suite() {
    const statusEl = document.querySelector("#fault-status");
    statusEl.textContent =
      "Running Week 4 baseline, safe-gate check, exploration records, and Week 5 model training/comparison. This creates 33 local scenario runs with the default settings…";
    try {
      const response = await fetch(`${api}/api/evaluation/run-week4-5-suite`, {
        method: "POST",
        headers,
        body: JSON.stringify({ baseline_runs_per_scenario: 3, ml_runs_per_scenario: 3 }),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || response.statusText);

      setPipelineStage("verify");
      statusEl.textContent =
        `Completed Week 4 + Week 5 Suite! Model ${data.model_metrics.model_version} trained (held-out ROC-AUC: ${data.model_metrics.roc_auc ?? "n/a"}, Brier: ${data.model_metrics.brier_score}). Compare Week 4 Naive vs Week 5 ML below!`;
      await refreshWeek45Evaluation();
      await refreshWeek67Evaluation();
      await refreshWeek3Evaluation();
      await refreshTimeline();
      await refreshLogs();
      await checkService();
    } catch (error) {
      statusEl.textContent = `Suite failed: ${error.message}`;
    }
  }

  async function runWeek67Suite() {
    const statusEl = document.querySelector("#fault-status");
    const repeats = Number(document.querySelector("#week67-run-count").value);
    statusEl.textContent = `Running ${repeats * 16} balanced local comparison runs. This makes real HTTP verification requests and uses Gemini for Week 7 action selection…`;
    try {
      const response = await fetch(`${api}/api/evaluation/run-week6-7-suite`, {
        method: "POST",
        headers,
        body: JSON.stringify({ runs_per_scenario: repeats, include_llm_only: true }),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || response.statusText);
      statusEl.textContent = `Week 6–7 comparison completed: ${data.runs_executed} runs. Results refreshed below.`;
      await refreshWeek67Evaluation();
      await refreshWeek45Evaluation();
      await refreshTimeline();
      await refreshLogs();
      await checkService();
    } catch (error) {
      statusEl.textContent = `Week 6–7 comparison failed: ${error.message}`;
    }
  }

  async function refreshWeek45Evaluation() {
    try {
      const response = await fetch(`${api}/api/evaluation/week4-5`, { headers });
      const data = await response.json();
      if (!response.ok) return;

      const wk4 = data.week4_naive_baseline || {};
      const wk5 = data.week5_ml_guided || {};
      const imb = data.class_imbalance || {};
      const ml = data.ml_model || {};

      document.querySelector("#wk4-acc").textContent =
        wk4.success_rate == null ? "—" : `${(wk4.success_rate * 100).toFixed(1)}% (${wk4.count} runs)`;
      document.querySelector("#wk4-mttr").textContent =
        wk4.mean_mttr_seconds == null
          ? "Mean MTTR: —"
          : `Mean MTTR: ${wk4.mean_mttr_seconds} s · 95% CI: [${(wk4.wilson_95_ci[0]*100).toFixed(0)}%, ${(wk4.wilson_95_ci[1]*100).toFixed(0)}%]`;

      document.querySelector("#wk5-acc").textContent =
        wk5.success_rate == null ? "—" : `${(wk5.success_rate * 100).toFixed(1)}% (${wk5.count} runs)`;
      document.querySelector("#wk5-mttr").textContent =
        wk5.mean_mttr_seconds == null
          ? "Mean MTTR: —"
          : `Mean MTTR: ${wk5.mean_mttr_seconds} s · 95% CI: [${(wk5.wilson_95_ci[0]*100).toFixed(0)}%, ${(wk5.wilson_95_ci[1]*100).toFixed(0)}%]`;

      document.querySelector("#class-bal").textContent =
        `${imb.success_count || 0} Success / ${imb.failure_count || 0} Fail`;
      if (ml && ml.class_balance) {
        document.querySelector("#class-weights").textContent =
          `Balanced Weights: w_pos=${ml.class_balance.balanced_weight_success}, w_neg=${ml.class_balance.balanced_weight_failure}`;
      }

      if (ml && ml.model_version && ml.accuracy != null) {
        document.querySelector("#active-model-badge").textContent = ml.model_version;
        document.querySelector("#active-model-sub").textContent =
          `Trained on N=${ml.sample_count} labeled remediation runs (LogisticRegression + Ridge)`;
        document.querySelector("#ml-auc-brier").textContent =
          `AUC (held-out): ${ml.roc_auc == null ? "n/a" : ml.roc_auc.toFixed(3)} · Brier: ${ml.brier_score.toFixed(4)}`;
        document.querySelector("#ml-prf").textContent =
          `Precision: ${(ml.precision*100).toFixed(1)}% · Recall: ${(ml.recall*100).toFixed(1)}% · ECE: ${ml.expected_calibration_error.toFixed(4)}`;

        const calTbody = document.querySelector("#ml-cal-tbody");
        calTbody.innerHTML = (ml.calibration_curve || []).map((b) => `
          <tr>
            <td>${b.bin}</td>
            <td>${b.count}</td>
            <td>${b.mean_predicted_prob == null ? "—" : (b.mean_predicted_prob * 100).toFixed(1) + "%"}</td>
            <td>${b.actual_success_rate == null ? "—" : (b.actual_success_rate * 100).toFixed(1) + "%"}</td>
            <td>${b.calibration_gap == null ? "—" : (b.calibration_gap * 100).toFixed(1) + "%"}</td>
          </tr>
        `).join("");
      }

      const remTbody = document.querySelector("#remediation-history-tbody");
      if (data.recent_remediations && data.recent_remediations.length > 0) {
        remTbody.innerHTML = data.recent_remediations.slice(0, 10).map((r) => {
          const outBadge = r.outcome_status === "success" ? "ok" : r.outcome_status === "failure" ? "err" : "warn";
          const riskBadge = r.risk_level === "R0" ? "ok" : r.risk_level === "R3" ? "err" : "warn";
          return `
            <tr>
              <td><code>${r.run_id}</code><div class="muted">${r.scenario_id}</div></td>
              <td><span class="badge">${r.policy_mode}</span></td>
              <td><code>${r.chosen_action_id}</code></td>
              <td><span class="badge ${riskBadge}">${r.risk_level}</span> (${r.approval_status})</td>
              <td>${r.predicted_success_prob != null ? (r.predicted_success_prob * 100).toFixed(1) + "%" : "—"}</td>
              <td>
                <span class="badge ${outBadge}">${r.outcome_status.toUpperCase()}</span>
                ${r.actual_mttr_seconds != null ? r.actual_mttr_seconds + " s" : ""}
              </td>
            </tr>
          `;
        }).join("");
      }
    } catch (error) {
      console.error("Failed to refresh Week 4-5 evaluation:", error);
    }
  }

  async function refreshWeek3Evaluation() {
    try {
      const response = await fetch(`${api}/api/evaluation/week3`, { headers });
      const data = await response.json();
      if (!response.ok) return;

      document.querySelector("#small-sample-banner").textContent = data.small_sample_warning || "";
      document.querySelector("#eval-n").textContent = data.sample_count;
      document.querySelector("#eval-acc").textContent =
        data.accuracy == null ? "—" : `${(data.accuracy * 100).toFixed(1)}%`;
      if (data.wilson_95_ci) {
        document.querySelector("#eval-ci").textContent =
          `95% CI: ${(data.wilson_95_ci[0] * 100).toFixed(0)}%–${(data.wilson_95_ci[1] * 100).toFixed(0)}%`;
      }
      document.querySelector("#eval-brier").textContent =
        data.brier_score == null ? "—" : data.brier_score.toFixed(4);
      document.querySelector("#eval-regret").textContent =
        (data.cumulative_regret || 0).toFixed(4);
    } catch (error) {
      console.error(error);
    }
  }

  async function refreshWeek67Evaluation() {
    const status = document.querySelector("#wk67-status");
    try {
      const response = await fetch(`${api}/api/evaluation/week6-7`, { headers });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || response.statusText);
      const labels = {
        week4_naive: "Rule-based (Week 4)",
        week5_ml: "ML-guided (Week 5)",
        week6_ucb: "Experience UCB (Week 6)",
        week7_llm_only: "LLM-only (Week 7)",
      };
      const table = document.querySelector("#wk67-policy-table");
      table.replaceChildren();
      Object.entries(labels).forEach(([mode, label]) => {
        const item = data.policy_comparison[mode] || {};
        const tr = document.createElement("tr");
        const ci = item.count ? ` [${(item.wilson_95_ci[0] * 100).toFixed(1)}–${(item.wilson_95_ci[1] * 100).toFixed(1)}%]` : "";
        [label, String(item.count || 0), item.success_rate == null ? "—" : `${(item.success_rate * 100).toFixed(1)}%${ci}`,
          item.mean_success_mttr_seconds == null ? "—" : `${item.mean_success_mttr_seconds} s`].forEach((value) => {
          const td = document.createElement("td");
          td.textContent = value;
          tr.appendChild(td);
        });
        table.appendChild(tr);
      });
      document.querySelector("#wk6-regret").textContent =
        `${data.week6_estimated_regret.cumulative_estimated_regret.toFixed(4)} (estimated)`;
      document.querySelector("#wk7-holdout").textContent = data.held_out_generalization
        ? JSON.stringify(data.held_out_generalization, null, 2)
        : "No held-out model evaluation is recorded yet. Run the Week 5 training suite first; Week 7 still needs a separately held-out incident variant for a generalization claim.";
      status.textContent = `${data.sample_count} completed runs included. Exploration-only runs and inconclusive outcomes are excluded.`;
    } catch (error) {
      status.textContent = `Week 6–7 evaluation unavailable: ${error.message}`;
    }
  }

  async function refreshTimeline() {
    try {
      const incResp = await fetch(`${api}/api/incidents`, { headers });
      const incidents = await incResp.json();
      const listEl = document.querySelector("#incident-timeline");

      if (!Array.isArray(incidents) || incidents.length === 0) {
        listEl.innerHTML = `<li class="muted">No incidents recorded yet. Inject a fault above to begin.</li>`;
        return;
      }

      listEl.innerHTML = incidents.slice(0, 10).map((inc) => {
        const badgeClass = inc.status === "resolved" ? "ok" : inc.status === "acknowledged" ? "warn" : "err";
        const durationText = inc.duration_seconds != null ? ` · Duration: ${inc.duration_seconds}s` : "";
        const diagText = inc.diagnosis_id ? ` · Diag: <code>${inc.diagnosis_id}</code>` : "";
        return `
          <li class="timeline-item ${inc.status}">
            <div>
              <span class="badge ${badgeClass}">${inc.status.toUpperCase()}</span>
              <strong>${inc.scenario_id}</strong>
              <span class="muted">(${inc.run_id || "no-run-id"})</span>
            </div>
            <div>${inc.description}</div>
            <div class="muted">${inc.created_at || ""}${durationText}${diagText}</div>
          </li>
        `;
      }).join("");
    } catch (error) {
      document.querySelector("#incident-timeline").innerHTML = `<li class="muted">Error loading timeline: ${error.message}</li>`;
    }
  }

  async function refreshLogs() {
    try {
      const response = await fetch(`${api}/api/logs?limit=15`, { headers });
      const data = await response.json();
      const logsEl = document.querySelector("#app-logs");
      if (!response.ok || !data.logs || data.logs.length === 0) {
        logsEl.textContent = "No structured logs recorded yet.";
        return;
      }
      logsEl.textContent = data.logs
        .map((l) => `[${l.created_at ? l.created_at.slice(11, 19) : ""}] [${l.level}] (${l.component} | ${l.evidence_id}) ${l.message}`)
        .join("\n");
    } catch (error) {
      document.querySelector("#app-logs").textContent = `Logs unavailable: ${error.message}`;
    }
  }

  document.querySelector("#refresh").addEventListener("click", checkService);
  document.querySelector("#run-diagnosis").addEventListener("click", runDiagnosis);
  document.querySelector("#propose-remediation").addEventListener("click", proposeRemediation);
  document.querySelector("#run-week4-5-suite").addEventListener("click", runWeek45Suite);
  document.querySelector("#run-week67-suite").addEventListener("click", runWeek67Suite);
  document.querySelector("#refresh-week67").addEventListener("click", refreshWeek67Evaluation);

  document.querySelectorAll("[data-inject]").forEach((button) => {
    button.addEventListener("click", async () => {
      const scenario = button.dataset.inject;
      setPipelineStage("detect");
      const response = await fetch(`${api}/_test/faults/${scenario}`, { method: "PUT", headers });
      const data = await response.json();
      document.querySelector("#fault-status").textContent = response.ok
        ? `Injected ${scenario} (run_id: ${data.run_id}). Now click “3. Propose Fixes + ML Predictions” in the top-right!`
        : data.detail;
      await checkService();
      await refreshTimeline();
      await refreshLogs();
    });
  });

  document.querySelectorAll("[data-clear]").forEach((button) => {
    button.addEventListener("click", async () => {
      const scenario = button.dataset.clear;
      const response = await fetch(`${api}/_test/faults/${scenario}`, { method: "DELETE", headers });
      const data = await response.json();
      document.querySelector("#fault-status").textContent = response.ok
        ? `Cleared ${scenario} (${data.cleared_run_id || ""}).`
        : data.detail;
      await checkService();
      await refreshTimeline();
      await refreshLogs();
    });
  });

  refreshTelemetry();
  refreshTimeline();
  refreshLogs();
  refreshWeek3Evaluation();
  refreshWeek45Evaluation();
  refreshWeek67Evaluation();
  window.setInterval(refreshTelemetry, 8000);
})();
