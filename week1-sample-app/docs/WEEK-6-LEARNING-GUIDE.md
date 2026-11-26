# Week 6 — Experience Memory and Explore/Exploit Learning

## Goal

Use the outcome of verified earlier remediations to choose an action for a later incident. The agent retrieves completed experiences for the diagnosed component, then ranks safe candidates with **UCB1** (upper confidence bound). The existing R0–R3 gate is still authoritative: blocked actions are never selected, and R1/R2 execution still needs the operator approval already required by the Week 4 flow.

## What happens in the code

1. Week 3 produces the diagnosis and pre-action evidence.
2. Week 5 scores candidate success probability and MTTR.
3. Week 6 retrieves completed `success`/`failure` rows from `remediation_runs` for the diagnosed component (`api`, `database`, or `cache`). It does not retrieve by injected ground-truth scenario.
4. UCB1 uses each action's observed success rate plus an uncertainty bonus. Actions with no history get tried first, but only when the safety gate allows them.
5. The usual explicit approval, one-time execution claim, 20 real HTTP probes, and persisted outcome still apply.

The chosen UCB scores and experience counts are stored with the candidate JSON. Exploration-only Week 4 training rows are not treated as normal learning experiences.

## Learn the idea

For an action with `n` past outcomes and observed success rate `p`, UCB1 uses:

```text
score = p + c * sqrt(2 * ln(total observations) / n)
```

The first term favors actions that have worked. The second gives some priority to actions with little evidence. `c=1` is the demo setting, not a tuned production value. This is a contextual bandit-style policy with a coarse context (diagnosed component), not reinforcement learning over arbitrary service states.

## Run it

From PowerShell:

```powershell
cd "D:\SRE Agent\week1-sample-app"
Copy-Item .env.example .env
notepad .env
```

Put the Gemini key after `GEMINI_API_KEY=` in `.env`. Keep the file local; `.env` is ignored by Git. Do not paste the key into chat, source files, or screenshots. Then:

```powershell
docker compose up --build -d
```

Open `http://localhost:8080`, inject a fault, choose **Week 6 · Experience UCB**, propose a fix, and explicitly approve/execute it. Repeat the same incident type a few times. Refresh the Week 6–7 panel to inspect the action's experience count and estimated cumulative regret.

To retrieve stored experiences directly, use `/api/experiences/retrieve?diagnosed_component=api` with the usual `X-Demo-Token: local-dev-token` header (replace `api` with `database` or `cache`).

## Interpret results carefully

One repeated incident is a working demo, not proof of learning. Compare multiple runs with the same scenario mix and report counts plus 95% Wilson intervals. The Week 6 regret value is explicitly an **estimated pseudo-regret** based on prior empirical action success rates; it is not counterfactual truth because only the chosen action is executed.

### Week 6 Friday demo

- Same diagnosis context occurs repeatedly.
- The second and later proposals show retrieved experience counts and UCB scores.
- The chosen action passes the existing risk and approval gate.
- Actual HTTP verification and outcomes appear in the dashboard.
- Team records where the decision improved, stayed the same, or got worse.
