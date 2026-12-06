# SRE-Agent role console design system

## Direction

All roles use a light, neutral canvas, forest-green navigation, quiet teal and mint accents, amber caution, and red critical states. Role identity comes from information density and control emphasis while the same typography, status language, components, and four workspace sections remain shared.

- **Viewer — Status report:** paper-tinted canvas, horizontal navigation, plain-language hierarchy, read-only controls and compact telemetry. Existing role code hides diagnosis, candidates and mutation actions.
- **Operator — Incident desk:** compact forest rail, sticky action row, mission progress and response workspace. The operator hold-to-approve flow is retained.
- **Admin — Reliability lab:** subtle graph grid, structured control panels, and a clear fault switch bank. Existing admin-only benchmark and fault controls are retained.

The shell is responsive at desktop, tablet and phone widths. No API routes, contracts, role checks, or action handlers were changed by the visual layer. `role-console.css` only reads the authenticated `body[data-role]` set by `ui-fx.js`.

## Shared tokens

The token source is the `:root` block in `frontend/role-console.css`.

| Group | Tokens / values |
| --- | --- |
| Brand | `--forest: #173c31`; `--forest-deep: #102b23`; `--sage: #287354`; `--teal: #27777b` |
| Surface | `--canvas: #f5f6f2`; white cards; `--border: #d9e0da` |
| Text | `--text: #172a23`; `--muted: #53645b` |
| Shape | 9px shared radius, hairline borders, low-elevation shadow |
| Motion | 180ms shared transitions, reduced-motion override |
| Status | Healthy green, degraded/critical amber/red as existing status classes specify, unknown neutral; each status retains its visible text |
| Type | Self-hosted IBM Plex Sans variable face and IBM Plex Mono for identifiers, metrics and logs |

Existing inline status components preserve their status labels and icons. The UI uses the existing SVG stroke icon set. Keyboard focus has a high-contrast outline; reduced-motion preferences disable animation.

## Information design

The four existing navigation areas are Incident Operations, Benchmarks & ML, Drift & Log Lab, and Audit Trail & Logs. The frontend continues using its existing API loading functions and role filtering. Missing values remain the current em dash, loading, or empty state; no chart series, baseline multiple, actor, or incident event is fabricated. Fault visualization reflects active fault state supplied by the telemetry stream. The customer experience mini-store is existing sample content and remains explicitly labeled sample data.

Admin severity chips and free-text search are backed by the already loaded `/api/logs` response. Timeline chips are backed by `/api/incidents`. The available payloads do not supply a guaranteed actor field on application logs or an event-by-event flight-recorder stream to the current page, so no actor filter or fabricated timeline was added.

## References

- Grafana recommends a clear dashboard story and removing visual noise: [Dashboard best practices](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/best-practices/).
- Grafana Service Center organizes service health and incidents as an operational workflow: [Service Center overview](https://grafana.com/docs/grafana-cloud/observe-and-act/alert-and-measure-reliability/service-center/overview/).
- GitLab incident timelines emphasize timestamped, ordered events: [Incident timeline events](https://docs.gitlab.com/operations/incident_management/incident_timeline_events/).

## Validation status

Implementation was reviewed against the route calls and role behavior in `frontend/index.html`, `frontend/auth.js`, and `frontend/ui-fx.js`. IBM Plex font files and the OFL license are self-hosted under `frontend/fonts/`; no JavaScript dependency or external request was added. Browser screenshots, axe, and live backend verification remain pending because this environment has no frontend test/browser package and cannot open the local server socket. See `FEATURE_PARITY.md` for row-level evidence state.
