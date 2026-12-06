# UI feature parity contract

Inventory of the current static console (`frontend/index.html`, `auth.js`, and `ui-fx.js`) before redesign. The signed-in role comes from the API login/session; the frontend does not provide a role override. Backend authorization remains authoritative.

**Verification status:** inventory and presentation implementation complete; per-row browser evidence remains pending. Cells stay unchecked until screenshots or interaction tests verify each role and state; conceptual reference SVGs are not counted as verification evidence. A role is marked “hidden” only where the current frontend hides the widget/control for that role.

## Shared shell and authentication

| Surface / widget | Current behavior and states | Viewer | Operator | Admin | API / source | Redesign evidence |
|---|---|---|---|---|---|---|
| Sign-in overlay | Username/password form; loading submit; invalid credentials and API-unreachable error; successful login reloads console. | Same | Same | Same | `POST /api/auth/login`; `frontend/auth.js` | ⬜ pending |
| Session / identity | Stores session in sessionStorage; `GET /api/auth/me` fallback; 401 clears session and returns to login. | Same | Same | Same | `/api/auth/me`; `auth.js` | ⬜ pending |
| Brand and navigation | Desktop navigation; Viewer uses horizontal top navigation, Operator/Admin use forest rail; compact horizontal navigation on mobile. Four tabs: Incident Operations, Benchmarks & ML, Drift & Log Lab, Audit Trail & Logs. | All tabs | All tabs | All tabs | Client-side tab switch; `index.html`, role CSS | ⬜ browser evidence pending |
| External links / sound | Grafana, Prometheus, FastAPI docs links; UI sound toggle. | Visible | Visible | Visible | Links to local services; local Web Audio only | ⬜ pending |
| User chip and sign out | Username, backend role badge, avatar initial, sign-out button. | Visible | Visible | Visible | Session identity; `auth.js`, `ui-fx.js` | ⬜ pending |
| Role banner / locked action feedback | Viewer and Operator get explanatory banner. Admin currently has no role banner. Inaccessible actions are hidden or marked locked and blocked in capture phase with a role explanation. | Read-only banner; controls hidden | Operator banner; admin controls hidden; R2 execution requires press-and-hold | Fault/benchmark controls available | Role from `/api/auth/me`; backend still authorizes | ⬜ pending |
| Header service status | Starts “Checking”; health result displays healthy/degraded; errors toast and health value becomes Unreachable. | Visible | Visible | Visible | `GET /health` | ⬜ pending |

## Incident Operations (`#tab-ops`)

| Surface / widget | Current behavior and states | Viewer | Operator | Admin | API / source | Redesign evidence |
|---|---|---|---|---|---|---|
| Workflow action bar | Check Service, AI Diagnosis, policy selector, Propose Fixes, jump to Benchmarks. Diagnosis and propose require operator; check service is read-only. | Whole bar hidden | Check, diagnose, select policy, propose | All available | `GET /health`; `POST /api/diagnose`; `POST /api/remediation/propose` | ⬜ pending |
| Four-stage stepper | Detect, Diagnose, Predict & Gate, Verify & MTTR; updates as workflow progresses. | Hidden with action bar | Visible | Visible | Local workflow state from existing actions | ⬜ pending |
| Health/telemetry/model KPIs | Service health/dependency summary; API p95 latency; 5xx rate; active model and sample count. Loading markers; telemetry errors render Offline. | Visible | Visible | Visible | `GET /health`, `/api/telemetry`, `/api/evaluation/remediation`, `/api/summary`; SSE `/api/stream/telemetry` | ⬜ pending |
| “What users experience” live panel | Illustrative sample page/catalog/cart/checkout; state follows active fault stream. Shows Connecting, affected, recovered, or all-working. Content is explicitly labeled sample. | Visible | Visible | Visible | SSE `/api/stream/telemetry`; fault-to-feature mapping is frontend sample presentation | ⬜ pending |
| Controlled fault injection | Six toggles: API latency, DB unavailable, cache unavailable, API errors, partial cache degradation, compound DB+latency. Active state/status and health refresh. | Card hidden | Card hidden | All toggles | `PUT/DELETE /_test/faults/{scenario}` | ⬜ pending |
| Operator incident desk | Operator-only banner (all clear / needs action), elapsed timer, recovery step tracker, shift summary and recent resolved incidents. Live connection state; empty resolved list. | Not shown | Visible | Not shown (operator-only by current role condition) | SSE `/api/stream/telemetry`; `GET /api/incidents` | ⬜ pending |
| Ranked remediation candidates | Empty “No candidates yet”; proposed candidate rows show action, target, estimated MTTR, success probability, risk level, recommendation, safety gate. | Candidate card hidden | Visible; actions may be safety-gated | Visible; actions may be safety-gated | `POST /api/remediation/propose` | ⬜ pending |
| Approve & execute | Button appears only for allowed candidates. R2 Operator action requires one-second hold; otherwise button click. Execution state shows verifying and result. | Hidden | Operator only; R2 hold confirmation | Admin can execute; R2 hold decoration applies only to Operator | `POST /api/remediation/execute` with existing approval field | ⬜ pending |
| Recovery verification | Twenty probe ticks, summary status, count and MTTR after execution; initially waiting. | Candidate/verification card hidden | Visible | Visible | Execution response; no new endpoint | ⬜ pending |
| Root-cause diagnosis and evidence | Initial prompt; after diagnosis shows cause, component, confidence, source, evidence citations. | Diagnosis card hidden | Visible | Visible | `POST /api/diagnose` or proposal response | ⬜ pending |
| Diagnosis feature drawer | Collapsible pre-action feature JSON; initial “No diagnosis run yet”. | Drawer parent hidden with diagnosis card | Visible | Visible | Extracted features from diagnose/propose response | ⬜ pending |
| Diagnosis calibration | Sample count, accuracy with Wilson CI, Brier score, cumulative regret and small-sample note. | Visible | Visible | Visible | `GET /api/evaluation/diagnosis` | ⬜ pending |

## Benchmarks & ML (`#tab-bench`)

| Surface / widget | Current behavior and states | Viewer | Operator | Admin | API / source | Redesign evidence |
|---|---|---|---|---|---|---|
| Training / comparison controls | Training suite, repeats-per-scenario selector (1/2/5/15), comparison suite, refresh results. Admin-only training, selector and comparison controls hidden for Viewer and Operator. | Refresh only | Refresh only | All controls | `POST /api/evaluation/run-training-suite`; `POST /api/evaluation/run-benchmark-suite`; refresh loads evaluation routes | ⬜ pending |
| Benchmark progress | Indeterminate progress indicator and elapsed timer while a suite runs. | Not available | Not available | Visible during run | Client-side timing around existing run endpoints | ⬜ pending |
| Baseline and ML KPIs | Naive and ML success rates/counts and mean MTTR; class balance/weights; model ROC-AUC, Brier, precision, recall, calibration error. No-run values shown as dashes or “No runs yet”. | Visible | Visible | Visible | `GET /api/evaluation/remediation` | ⬜ pending |
| Policy leaderboard | Completed-run count, policy success rate, Wilson interval, mean success MTTR; empty/default metrics where no policy runs. | Visible | Visible | Visible | `GET /api/evaluation/bandit` | ⬜ pending |
| Regret and held-out metrics | Empirical cumulative regret note; collapsible held-out tiles/JSON and copy JSON action. | Visible | Visible | Visible | `/api/evaluation/bandit` held-out data | ⬜ pending |
| Calibration chart | Predicted vs actual calibration curve and bin bars, shown when curve data exists. | Visible | Visible | Visible | `/api/evaluation/remediation` model calibration data | ⬜ pending |

## Drift & Log Lab (`#tab-lab`)

| Surface / widget | Current behavior and states | Viewer | Operator | Admin | API / source | Redesign evidence |
|---|---|---|---|---|---|---|
| Regime drift demo | Button plus not-run state; result tiles show policy results, switch lag and run metadata; endpoint errors are shown inline. | Available | Available | Available | `GET /api/evaluation/drift-demo` | ⬜ pending |
| Synthetic multi-stack log replay | Button plus not-run state; result shows fixture count, accuracy and noise filtering; card hidden for Viewer; endpoint errors inline. | Card hidden | Available | Available | `POST /api/diagnosis/replay-synthetic-logs` | ⬜ pending |

## Audit Trail & Logs (`#tab-audit`)

| Surface / widget | Current behavior and states | Viewer | Operator | Admin | API / source | Redesign evidence |
|---|---|---|---|---|---|---|
| Remediation audit table | Run ID/scenario, policy, selected action, risk, predicted probability, outcome, MTTR; loading and no-matching-runs states. Policy filter chips. | Read-only visible | Read-only visible | Read-only visible | `/api/evaluation/remediation` | ⬜ pending |
| Incident timeline | Incident status, name, run ID, description, created time, duration; All/Resolved/Open filters; loading and no-incidents states. | Read-only visible | Read-only visible | Read-only visible | `GET /api/incidents` | ⬜ pending |
| Structured application/fault logs | Up to 30 logs; text search and ALL/INFO/WARN/ERROR filters; loading and no-matching-logs states. | Read-only visible | Read-only visible | Read-only visible | `GET /api/logs?limit=30` | ⬜ pending |
| Failure / authorization states | Login reappears on 401. Action handlers surface failures via toast; some read-only evaluation/history/log loaders currently swallow fetch errors and can remain on loading/empty-looking content. | Same as API response | Same as API response | Same as API response | Existing API status handling; no client role override | ⬜ pending |

## Permission and implementation notes

- `frontend/ui-fx.js` defines the frontend presentation rules: Viewer has read-only incident/benchmark/audit views, keeps the drift demo and hides incident actions, diagnosis, candidates, fault controls, and log replay. Operator gets the incident workflow and log replay; fault injection and benchmark-running controls are hidden. The operator-specific desk is rendered only for `operator`. Admin gets the full existing controls.
- `frontend/auth.js` obtains identity from the login response or `/api/auth/me`; it does not offer a role-preview switcher. `/api/auth/*` session auth and `api/auth.py` route authorization are the enforcement contract.
- Preserve existing element IDs, `data-*` attributes, routes, request payloads, and role visibility. New visual layouts must render the same nodes or keep stable IDs for existing handlers.
