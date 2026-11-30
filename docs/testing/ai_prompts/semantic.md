# AI prompt pattern 3: semantic testing

Derive semantic pytest tests from the stated requirements and examples for `calculate_discount`, then from the detector contract. Cover equivalence classes and boundaries, including 2.99, 3.00, 3.01, zero variance, empty/missing/malformed inputs where applicable. State each expected result from a cited requirement. Flag any behavior that is not specified instead of hallucinating an assertion. Mark generated tests `@pytest.mark.ai_generated`; engineers decide whether to keep, edit, or reject.
