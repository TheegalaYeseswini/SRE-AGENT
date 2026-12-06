# SRE-Agent role console design system

## Direction

All roles use a light canvas, the shared heartbeat wordmark and four workspace sections. Each role has its own surface and accent family while the same typography, status language, icon stroke, and component behavior remain shared. The layouts favor editorial report structure, incident-command density, and a fault-control instrument panel over repeated KPI card grids.

- **Viewer — Status Observatory:** warm paper (`#f4f0e5`) and olive, editorial headline, horizontal navigation, thin rules, a clear status readout, and quiet telemetry. Existing role code hides diagnosis, candidates and mutation actions.
- **Operator — Incident Command:** cool mist (`#edf3f4`) and petrol blue, compact rail, incident response banner, sticky action strip, mission progress, and dense candidate review. The operator hold-to-approve flow is retained.
- **Admin — Reliability Lab:** stone (`#eef2ee`) and forest green with copper safety accents, restrained blueprint grid, tool-like fault switch bank, and separate response and control areas. Existing admin-only benchmark and fault controls are retained.

The shell is responsive at desktop, tablet and phone widths. No API routes, contracts, role checks, or action handlers were changed by the visual layer. `role-console.css` only reads the authenticated `body[data-role]` set by `ui-fx.js`. The existing “What users experience” panel remains inside Incident Operations for all roles; its sample storefront stays labeled as sample and its state continues to follow the backend fault stream.

## Shared tokens

Shared token defaults live in `:root` in `frontend/role-console.css`; the authenticated `data-role` layers in `viewer.css`, `operator.css`, and `admin.css` override the palette tokens for each role.

| Group | Tokens / values |
| --- | --- |
| Shared brand | `--forest`, pulse wordmark, consistent status semantics, and shared IBM Plex typography |
| Viewer theme | `--canvas: #f4f0e5`; paper panels; olive emphasis `#586844`; rust editorial accent `#9c5035` |
| Operator theme | `--canvas: #edf3f4`; mist panels; deep petrol `#153f4b`; response accent `#246b80` |
| Admin theme | `--canvas: #eef2ee`; stone panels; forest green `#1d4435`; copper risk accent `#9a5734` |
| Text | High-contrast role ink and muted labels scoped by role token layer |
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
- Grafana’s Service Center puts service context, dependencies, and incident state together: [Service Center view](https://grafana.com/docs/service-model/overview/).
- Grafana incident investigation uses a shared timeline to keep responders oriented: [Investigate incidents](https://grafana.com/docs/grafana-cloud/observe-and-act/respond-to-incidents/manage-incidents/investigate/).
- GitLab incident timelines emphasize timestamped, ordered events: [Incident timeline events](https://docs.gitlab.com/operations/incident_management/incident_timeline_events/).

## Validation status

Implementation was reviewed against the route calls and role behavior in `frontend/index.html`, `frontend/auth.js`, and `frontend/ui-fx.js`. IBM Plex font files and the OFL license are self-hosted under `frontend/fonts/`; no JavaScript dependency or external request was added. Browser screenshots, axe, and live backend verification remain pending because this environment has no frontend test/browser package and cannot open the local server socket. See `FEATURE_PARITY.md` for row-level evidence state.
