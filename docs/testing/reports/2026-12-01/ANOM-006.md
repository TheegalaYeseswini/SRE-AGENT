# ANOM-006: Unregistered integration pytest marker

- **Severity:** Medium
- **Status:** Fixed and regression verified in run 021
- **Steps to reproduce:** Run `pytest` with the newly added PostgreSQL integration module and `--strict-markers` enabled.
- **Evidence:** Run 019 collection stopped with `'integration' not found in markers configuration option`.
- **Root cause:** `tests/integration/test_target_incident_api.py` used `pytest.mark.integration`, but `pyproject.toml` did not register that marker.
- **Fix commit:** Pending
- **Regression test ID:** T-REG-ANOM-006, full `pytest` run 021 after registering the marker.
- **Actual result:** Run 021 completed with 82 passed and 11 skipped; skips include service-dependent DB cases.
- **Verdict:** PASS (collection regression fixed); PostgreSQL behavior remains NOT_RUN locally.
