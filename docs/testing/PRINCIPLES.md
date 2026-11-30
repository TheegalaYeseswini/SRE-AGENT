# Testing principles

Testing executes software to find faults. Example: run detector samples at the configured breach boundary and check that a third consecutive breach opens an incident.

Verification checks consistency with a specification or design. Example: inspect the state transition table and statically verify every transition is explicitly allowed.

Validation executes the system in its intended operational setting to see whether it meets user needs. Example: a professor runs the Compose demo, approves a remediation in the dashboard, and observes recovery. This requires Docker and is currently `NOT_RUN` on the baseline host.

Debugging diagnoses the root cause of an observed error and corrects it. Example: investigate a failing rolling-window wrap-around test, identify an off-by-one index, fix it, then retain the failing example as a regression test.

Exhaustive testing is impossible for nontrivial software. Theoretical limits include undecidability results such as the halting problem. Practical limits include prohibitive time, compute, and cost. For a loop repeated 200 times with `b` possible paths per iteration, the upper bound is `b^200`; at `b=5`, `5^200 = 62230152778611417071440640537801242405902521687211671331011166147896988340353834411839448231257136169569665895551224821247160434722900390625 ≈ 6.223 × 10^139`. The exact integer is calculated and tested by `tests/lecture_exercises/test_path_count.py`.

Dijkstra's principle: testing can show the presence of bugs, not their absence. We prioritize tests by severity, likelihood, blast radius, safety implications, recent churn, and defect history. Approval/execution and state transitions receive the highest risk priority.

Defect prevention comes first: remove as many defects as possible before dynamic testing through design review, static analysis, type checks, security scans, and code review. CI is configured so those gates precede tests.

This project's evaluations use a closed set of injected faults. Passing them does not prove correct behavior for arbitrary production incidents.
