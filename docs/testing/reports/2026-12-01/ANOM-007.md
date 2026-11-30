# ANOM-007: Dashboard build output masked by legacy bind mount

- **Severity:** High (new dashboard would not be served by Compose)
- **Status:** Fixed and regression verified in run 022
- **Steps to reproduce:** Build `frontend` from `dashboard/Dockerfile`, then start the Compose service with its legacy bind mount.
- **Evidence:** Compose mounted `./frontend` over `/usr/share/nginx/html`, hiding the React/Vite build output in the image.
- **Root cause:** The legacy static dashboard mount remained after switching the service to the new multi-stage frontend image.
- **Fix commit:** Pending
- **Regression test ID:** T-CFG-ANOM-007, `tests/unit/test_compose_configuration.py::test_dashboard_image_is_not_hidden_by_legacy_bind_mount_anom_007`.
- **Actual result:** T-CFG-ANOM-007 passed as part of run 022 (83 passed, 11 skipped).
- **Verdict:** PASS
