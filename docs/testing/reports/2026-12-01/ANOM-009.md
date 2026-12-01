# ANOM-009: Coverage report percentages were mislabeled

- **Severity:** Medium
- **Status:** Fixed and verified in run 033
- **Steps to reproduce:** Compare `quality-regression-run-022.md` with coverage.py's XML summary from run 022.
- **Evidence:** The earlier report treated the `Cover` column as statement-only coverage and interpreted `BrPart` as uncovered branch outcomes. The XML records 229/319 statement lines and 51/78 branch outcomes for the core package in run 031.
- **Root cause:** Coverage.py's combined `Cover` percentage and partial-branch count were translated into separate statement and branch rates incorrectly.
- **Fix commit:** Pending
- **Regression test ID:** T-COV-009, `tests/unit/test_coverage_summary.py::test_coverage_summary_separates_core_demo_and_total_rates`.
- **Actual result:** Run 033 recalculated run 031 as core 71.79% statements / 65.38% branches, demo service 31.76% / 2.50%, all instrumented code 57.87% / 44.07%. Run 031's report and progress were corrected; historical run 022 report is retained and this anomaly documents its correction.
- **Verdict:** PASS
