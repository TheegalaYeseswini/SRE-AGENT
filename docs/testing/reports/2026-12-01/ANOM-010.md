# ANOM-010: Pytest temporary directory unavailable in sandbox

- **Severity:** Low
- **Status:** Resolved for this run by executing the approved test outside the sandbox
- **Steps to reproduce:** Run `tests/unit/test_coverage_summary.py` inside the restricted sandbox on Windows.
- **Evidence:** Run 032 failed during pytest setup because it could not create its numbered directory under the host Temp path. The coverage summarizer itself completed and printed rates.
- **Root cause:** The sandbox did not grant pytest's default temporary directory path for this execution.
- **Fix commit:** Pending
- **Regression test ID:** T-COV-009, rerun outside the sandbox in run 033.
- **Actual result:** Run 033 passed (1 passed); all static checks passed.
- **Verdict:** PASS after environment escalation.
