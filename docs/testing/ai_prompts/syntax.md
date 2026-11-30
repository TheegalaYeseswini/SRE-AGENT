# AI prompt pattern 2: syntax testing

Generate syntax-oriented tests for the supplied Python function. Check accepted argument types, missing arguments, unexpected keyword arguments, and invalid category representation. Use pytest and only call the actual function signature shown. Do not assume coercion behavior. Mark generated tests `@pytest.mark.ai_generated` for engineer review.
