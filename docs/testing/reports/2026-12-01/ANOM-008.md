# ANOM-008: Windows Prometheus platform collector WMI exception

- **Severity:** Medium
- **Status:** Closed as intermittent host diagnostic; follow-up runs 030 and 031 passed without the diagnostic
- **Steps to reproduce:** Import `demo-services/app.py` with the local Windows Python 3.12 environment while `prometheus-client` is installed.
- **Evidence:** `demo-services-run-027.txt` and `demo-services-run-029.txt` show `Windows fatal exception: code 0x8007000e` in `platform._wmi_query`, called by `platform_collector.PlatformCollector` during Prometheus client import. Pytest still completed with exit code 0 (7 passed in run 027; 8 passed in run 029).
- **Root cause:** The Prometheus Python client's default platform collector asks Windows for platform details via WMI; the host's WMI query raises an out-of-memory exception. This is host tooling behavior, not a caught application exception.
- **Fix commit:** Pending
- **Regression test ID:** T-ENV-008, repeat the focused demo-service tests on Windows and Ubuntu CI; current CI runner is Ubuntu.
- **Actual result:** The diagnostic appeared during runs 027 and 029 while tests still exited 0; it did not recur in focused run 030 or full run 031. No product code change was needed. Docker/Linux runtime behavior remains NOT_RUN.
- **Verdict:** PASS for assertions; transient host diagnostic closed, with Docker/Linux still NOT_RUN.
