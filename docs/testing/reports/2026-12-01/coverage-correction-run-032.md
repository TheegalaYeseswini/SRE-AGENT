# Coverage correction attempt 032

- **Test ID:** T-COV-009
- **Objective:** Recalculate coverage.py statement/branch rates and test the new XML summarizer.
- **Expected result:** Independently derived rates match the XML; summarizer unit test and static checks pass.
- **Preconditions:** Coverage XML from run 031; Python 3.12 and `.deps`.
- **Inputs:** `coverage-run-031.xml`, `scripts/summarize_coverage.py`, and its unit test.
- **Procedure:** Run the summarizer, `pytest tests/unit/test_coverage_summary.py`, Ruff, mypy, and Bandit.
- **Actual result:** Summary math succeeded (core 71.79% statements / 65.38% branches; demo 31.76% / 2.50%; all 57.87% / 44.07%). Pytest setup could not create its Windows Temp directory in the sandbox, mypy lacked defusedxml stubs, and Bandit rejected stdlib XML parsing.
- **Verdict:** BLOCKED for the test/static stages; follow-up fixes and rerun are recorded in run 033.
- **Evidence:** `coverage-correction-run-032.txt`.
