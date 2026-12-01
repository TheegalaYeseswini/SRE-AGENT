# ANOM-011: Injector handler trusted framework-only catalogue validation

- ID: ANOM-011
- Severity: Medium
- Steps to reproduce: Call the injector endpoint callable directly with `scenario="shell_command"` and a valid demo token, bypassing FastAPI's request validation.
- Evidence: Initial direct-call regression test did not raise. FastAPI HTTP requests constrain the field through its `Literal` annotation, but handler-level enforcement was absent.
- Root cause: Catalogue restriction existed only in framework parameter validation, not in the handler.
- Fix commit: Pending; explicit catalogue membership guard added in the working tree and run 037 passes.
- Regression Test ID: `test_injector_rejects_out_of_catalogue_scenarios` (`tests/unit/test_demo_service_api.py`).
- Status: Fixed locally; awaiting commit.
