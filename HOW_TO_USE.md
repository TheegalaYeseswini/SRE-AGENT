# SRE-AGENT — Complete User Guide & Hands-On Tutorials

Welcome to the **SRE-AGENT Autonomous Incident Response Platform**. This guide walks you through accessing the live web console, signing in, understanding the dashboard, and running **16 step-by-step fault injection and recovery tutorials** (covering single bugs, 2-bug combinations, 3-bug combinations, and real infrastructure chaos).

---

## 1. Accessing the Live Platform

1. Open any modern web browser (Chrome, Edge, Safari, or Firefox) on your laptop or phone.
2. Click or paste the live link into the address bar:
   - **Live URL:** `http://129.225.77.180`
   - *(Note: Make sure it starts with `http://`, not `https://`.)*

---

## 2. Login Credentials & Access Levels

On the **Welcome back** sign-in screen, enter one of the following accounts depending on what you want to do:

| Role | Username | Password | Permissions |
| :--- | :--- | :--- | :--- |
| **ADMIN** *(Recommended for Tutorials)* | `admin` | `admin-local-only` | Inject faults, run diagnosis, approve/execute fixes, run benchmark suites |
| **OPERATOR** | `operator` | `operator-local-only` | Run diagnosis and approve/execute remediation fixes |
| **VIEWER** | `viewer` | `viewer-local-only` | Read-only monitoring of health, results, and logs |

> **Tip:** To run the fault injection tutorials below, always sign in as **`admin`**.

---

## 3. Understanding the 4-Step Incident Workflow

Every tutorial in this guide follows the same autonomous SRE loop on the **Incident Operations** tab:

1. **Inject Fault(s):** Toggle one or more switches under the **Fault Injection** panel.
2. **Run Diagnosis:** Click **Run Diagnosis** so the AI agent collects live telemetry (Prometheus metrics, Loki logs, and health probes) and identifies the root cause with evidence.
3. **Review Ranked Candidates & Safety Gate:** Inspect the **Ranked Remediation Candidates** scored by the ML outcome predictor and check their **R0–R3 Safety Gate** risk level.
4. **Execute & Verify:** Click **Execute / Approve Fix** on the top-ranked remediation. Watch the **Latest Recovery Verification** bar run **20 live probes** to confirm the system is fully healthy again.

---

## 4. Single-Bug Tutorials (1 Fault Injection & Fix)

### Tutorial 1: API Error Spike (HTTP 500)
* **Goal:** Simulate a sudden wave of server crashes (`HTTP 500`) and let SRE-AGENT recover the API.
* **Steps:**
  1. In **Fault Injection**, toggle **API Error Spike** (`HTTP 500 · api`) **ON**.
  2. Wait 5–10 seconds for the telemetry error rate to climb.
  3. Click **Run Diagnosis** and verify the evidence flags elevated `5xx` error rates on the API service.
  4. In **Ranked Remediation Candidates**, select the top-ranked API recovery action (e.g., *Restart / Rollback API Fault*).
  5. Click **Execute Fix** and wait for all **20 green verification probes** to pass.

### Tutorial 2: Database Unavailable (HTTP 503)
* **Goal:** Simulate a total PostgreSQL database outage (`HTTP 503`).
* **Steps:**
  1. Toggle **Database Unavailable** (`HTTP 503 · database`) **ON**.
  2. Observe the health indicator drop and `503 Service Unavailable` errors appear in telemetry.
  3. Click **Run Diagnosis** to confirm the root cause is tied to database connectivity.
  4. Review the **Safety Gate** rating on the top database remediation candidate.
  5. Click **Execute Fix** and confirm recovery via the 20-probe verification bar.

### Tutorial 3: API Latency Spike
* **Goal:** Inject artificial response-time degradation without causing hard crashes.
* **Steps:**
  1. Toggle **API Latency** (`latency · api`) **ON**.
  2. Wait 10 seconds and observe p95/p99 latency spiking in the live telemetry stream.
  3. Click **Run Diagnosis** and verify the agent attributes the issue to high latency rather than `5xx` errors.
  4. Select the top latency-mitigation candidate and click **Execute Fix**.
  5. Confirm latency returns to baseline across all 20 verification probes.

### Tutorial 4: Cache Outage
* **Goal:** Simulate a Redis cache failure causing fallback pressure on the backend.
* **Steps:**
  1. Toggle **Cache Outage** (`cache`) **ON**.
  2. Click **Run Diagnosis** and inspect the log evidence showing cache connection/timeout errors.
  3. Review the ranked candidates and pick the top cache recovery action.
  4. Click **Execute Fix** and verify the 20 live probes turn green.

### Tutorial 5: Cache Corruption / Eviction (Flushable)
* **Goal:** Simulate stale or corrupted cache entries that require a targeted cache flush.
* **Steps:**
  1. Toggle **Cache Corruption / Flushable** (`cache · flushable`) **ON**.
  2. Click **Run Diagnosis** to confirm cache inconsistency/miss-rate anomalies.
  3. Select the **Flush Cache** remediation candidate (check its low R0/R1 risk badge).
  4. Click **Execute Fix** and confirm all 20 probes pass.

### Tutorial 6: Held-Out Compound Fault (DB + Latency)
* **Goal:** Test the agent on a built-in multi-signal held-out scenario.
* **Steps:**
  1. Toggle **Compound DB + Latency** (`Held-Out · multi-signal`) **ON**.
  2. Wait 10 seconds so both database errors and latency spikes register in telemetry.
  3. Click **Run Diagnosis** and inspect how the agent synthesizes multiple signals into one root-cause report.
  4. Execute the highest-ranked remediation plan and verify full recovery on the 20-probe bar.

---

## 5. Two-Bug Combination Tutorials (2 Faults Together)

> **Why test 2 bugs together?** Real production outages rarely happen in isolation. These tutorials test whether SRE-AGENT can prioritize the most critical failure first and clear both issues safely.

### Tutorial 7: API Error Spike + Database Unavailable
* **Inject:** Turn **ON** both **API Error Spike** and **Database Unavailable**.
* **Diagnose:** Click **Run Diagnosis**. Notice the evidence captures both `HTTP 500` and `HTTP 503` signals.
* **Fix:**
  1. Execute the top-ranked **Database** remediation first (restoring the dependency).
  2. If the 20-probe check still shows partial failure, click **Run Diagnosis** again.
  3. Execute the **API** remediation candidate to clear the remaining `500` errors and reach 20/20 green probes.

### Tutorial 8: API Latency + Cache Outage
* **Inject:** Turn **ON** both **API Latency** and **Cache Outage**.
* **Diagnose:** Click **Run Diagnosis** and observe how cache misses amplify API latency.
* **Fix:**
  1. Execute the top **Cache** recovery action first.
  2. Re-run **Diagnosis** to isolate the remaining API latency.
  3. Execute the **API Latency** fix and confirm 20/20 probes pass.

### Tutorial 9: Database Unavailable + Cache Outage
* **Inject:** Turn **ON** both **Database Unavailable** and **Cache Outage** (total data-tier blackout).
* **Diagnose:** Click **Run Diagnosis** and review the combined database + cache telemetry evidence.
* **Fix:**
  1. Execute the **Database** recovery action first.
  2. Execute the **Cache** recovery action second.
  3. Verify the 20-probe recovery bar turns completely green.

### Tutorial 10: API Error Spike + API Latency
* **Inject:** Turn **ON** both **API Error Spike** and **API Latency**.
* **Diagnose:** Click **Run Diagnosis** to see both high error rates and slow responses flagged on the `api` service.
* **Fix:**
  1. Execute the top-ranked remediation for the `api` error spike.
  2. Run a second **Diagnosis** if latency persists, then execute the latency mitigation.
  3. Confirm 20/20 probes pass.

### Tutorial 11: Cache Corruption + API Latency
* **Inject:** Turn **ON** both **Cache Corruption (Flushable)** and **API Latency**.
* **Diagnose:** Click **Run Diagnosis** and inspect the cache + latency evidence.
* **Fix:**
  1. Execute the **Cache Flush** candidate.
  2. Execute the **Latency** remediation candidate.
  3. Verify full recovery on the 20-probe verification bar.

### Tutorial 12: Database Unavailable + Cache Corruption
* **Inject:** Turn **ON** both **Database Unavailable** and **Cache Corruption (Flushable)**.
* **Diagnose:** Click **Run Diagnosis**.
* **Fix:**
  1. Restore the **Database** first so fresh data can be read.
  2. Run **Cache Flush** second so stale data is cleared and repopulated from the healthy database.
  3. Confirm 20/20 probes pass.

---

## 6. Three-Bug Combination Tutorials (3 Faults Together)

> **Advanced Stress Tests:** These scenarios simulate cascading multi-tier outages across the API, Cache, and Database layers simultaneously.

### Tutorial 13: Full-Stack Outage (Database + Cache + API Error Spike)
* **Inject:** Turn **ON** **Database Unavailable**, **Cache Outage**, and **API Error Spike** all at once.
* **Diagnose & Fix (Layered Recovery):**
  1. Click **Run Diagnosis** to capture the cascading failure.
  2. **Layer 1 (Data):** Execute the **Database** remediation candidate.
  3. **Layer 2 (Cache):** Re-run **Diagnosis** and execute the **Cache** remediation candidate.
  4. **Layer 3 (API):** Re-run **Diagnosis** and execute the **API Error** remediation candidate.
  5. Confirm the **Latest Recovery Verification** bar reaches **20/20 green probes**.

### Tutorial 14: Performance Meltdown (API Latency + Cache Outage + Cache Corruption)
* **Inject:** Turn **ON** **API Latency**, **Cache Outage**, and **Cache Corruption (Flushable)**.
* **Diagnose & Fix:**
  1. Click **Run Diagnosis**.
  2. Restore **Cache Outage** first, then execute **Cache Flush**.
  3. Re-run **Diagnosis** and execute the **API Latency** fix.
  4. Verify all 20 probes pass.

### Tutorial 15: Cascading Slowdown & Crash (Compound DB+Latency + API Error Spike + Cache Outage)
* **Inject:** Turn **ON** **Compound DB + Latency**, **API Error Spike**, and **Cache Outage**.
* **Diagnose & Fix:**
  1. Click **Run Diagnosis** and review the multi-signal root-cause breakdown.
  2. Execute the top-ranked **Database / Compound** remediation.
  3. Re-run **Diagnosis**, clear the **Cache Outage**, and finally clear the **API Error Spike**.
  4. Confirm 20/20 green probes.

---

## 7. Bonus Tutorial 16: Running Automated Benchmarks & Checking Audit Logs

Once you have practiced manual fault injection, explore the other two tabs in the top navigation bar:

1. **Benchmarks & ML Tab:**
   - Click **Run Benchmark Suite** or **Run Hard Suite** to watch SRE-AGENT automatically inject, diagnose, and remediate dozens of scenarios in sequence.
   - Review the **Bandit Learning** and **Outcome-Calibrated ML** charts to see how the agent improves its remediation rankings over time.
2. **Audit Trail & Logs Tab:**
   - Inspect the full history of every fault you injected, every AI diagnosis generated, every Safety Gate decision (`R0–R3`), and every 20-probe verification result.

---

## 8. Quick Troubleshooting

* **Can't see the Fault Injection switches?** Make sure you signed in as **`admin`** (`admin-local-only`), not `viewer` or `operator`.
* **Page won't load?** Confirm you are using `http://129.225.77.180` (not `https://`).
* **Want to reset everything cleanly?** Turn all Fault Injection toggles **OFF** and wait 10 seconds for the live telemetry to return to green.
