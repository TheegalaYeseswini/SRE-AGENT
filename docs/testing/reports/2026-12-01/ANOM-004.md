# ANOM-004: Wilson interval assertion excluded valid upper bound

- Severity: LOW (test defect)
- Steps to reproduce: run `pytest week1-sample-app/tests/test_week6_7.py::test_wilson_interval_reports_wide_uncertainty_for_small_samples`.
- Evidence: `_wilson(2, 2)` returns `[0.3424, 1.0]`; Wilson interval is clamped at 1.0 by implementation.
- Root cause: assertion required `high < 1.0`, excluding the documented valid clamped endpoint.
- Fix commit: recorded with the regression test.
- Regression test ID: `ANOM-004`, same test function.
- Status: FIXED.
