# ANOM-012: Outcome schema fixture missing newly required calibration fields

- ID: ANOM-012
- Severity: Low
- Steps to reproduce: Run `pytest -q` after expanding `contracts/outcome.schema.json` to include root cause, action, calibration probability, Brier score, and sample count.
- Evidence: Full regression run 041 failed the old outcome example with `root_cause is a required property`; 102 passed and 12 were skipped.
- Root Cause: The contract schema and Pydantic response were expanded, but the static JSON Schema fixture was not updated in the same change.
- Fix Commit: `1d43dd7` updates the fixture; full regression runs 042/044 pass.
- Regression Test ID: `test_valid_contract_examples[outcome.schema.json-valid3]` in `tests/contract/test_json_schemas.py`.
- Status: Fixed and committed on the feature branch.
