# Coverage correction verification 033

- **Test ID:** T-COV-009
- **Objective:** Verify the safe XML summarizer and coverage arithmetic regression test.
- **Expected result:** The run 031 XML yields separate statement and branch rates; the synthetic XML fixture produces independently expected totals; Ruff, mypy, and Bandit pass.
- **Preconditions:** Python 3.12.10, `defusedxml` installed in `.deps`; test run outside the sandbox because pytest's Temp directory was inaccessible there.
- **Inputs:** `coverage-run-031.xml` and the coverage-summary fixture.
- **Procedure:** Run `python scripts/summarize_coverage.py docs/testing/reports/2026-12-01/coverage-run-031.xml`; run the single pytest module with JUnit XML; then Ruff, mypy, and Bandit.
- **Actual result:** Core 229/319 statements (71.79%), 51/78 branches (65.38%); demo service 54/170 statements (31.76%), 1/40 branches (2.50%); all 283/489 statements (57.87%), 52/118 branches (44.07%). Test 1 passed. All static checks passed.
- **Verdict:** PASS
- **Evidence:** `coverage-summary-run-033.txt`, `junit-run-033.xml`.
