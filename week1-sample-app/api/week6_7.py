"""Week 6 experience retrieval/UCB policy and Week 7 evaluation summaries."""

from __future__ import annotations

import math
import json
import os
from collections import defaultdict
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

import psycopg
from fastapi import Depends, FastAPI, Header, HTTPException, Query


def load_action_experiences(database_url: str, diagnosed_component: str) -> list[dict[str, Any]]:
    """Load completed, non-exploration action outcomes for the diagnosed component.

    Ground-truth scenario labels are deliberately not used for retrieval: the
    policy only sees the diagnosis available at decision time.
    """
    with psycopg.connect(database_url) as connection:
        rows = connection.execute(
            "SELECT chosen_action_id, outcome_status, actual_mttr_seconds, policy_mode, run_id, completed_at "
            "FROM remediation_runs WHERE lower(diagnosed_component) = lower(%s) "
            "AND execution_status = 'completed' AND outcome_status IN ('success', 'failure') "
            "AND policy_mode <> 'exploration' "
            "AND verification_json->>'verification_version' = 'recovery-v2-paced' ORDER BY id ASC",
            (diagnosed_component,),
        ).fetchall()
    return [
        {
            "action_id": row[0],
            "success": row[1] == "success",
            "outcome_status": row[1],
            "actual_mttr_seconds": row[2],
            "policy_mode": row[3],
            "run_id": row[4],
            "completed_at": row[5].isoformat() if row[5] else None,
        }
        for row in rows
    ]


def select_ucb_candidate(
    candidates: list[dict[str, Any]], experiences: list[dict[str, Any]], exploration_weight: float = 1.0
) -> tuple[str, list[dict[str, Any]]]:
    """UCB1 choice over only safety-gate-approved candidates.

    Unseen arms are tried first in the existing deterministic candidate order.
    The human approval requirement is enforced later by the Week 4 execution gate.
    """
    safe = [c for c in candidates if c.get("safety_gate", {}).get("allowed")]
    if not safe:
        raise ValueError("No safety-gate-approved action candidates are available")
    stats: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    for item in experiences:
        slot = stats[item["action_id"]]
        slot[0] += 1
        slot[1] += int(bool(item["success"]))
    total = sum(v[0] for v in stats.values())
    scored: list[dict[str, Any]] = []
    for c in safe:
        n, wins = stats[c["action_id"]]
        if n == 0:
            score = 1.0 + exploration_weight
        else:
            score = wins / n + exploration_weight * math.sqrt(2.0 * math.log(max(1, total)) / n)
        scored.append({
            "action_id": c["action_id"],
            "successes": wins,
            "trials": n,
            "empirical_success_rate": round(wins / n, 4) if n else None,
            "ucb_score": round(score, 6),
            "exploration": n == 0,
        })
    selected = max(scored, key=lambda item: item["ucb_score"])["action_id"]
    return selected, scored


def select_llm_candidate(candidates: list[dict[str, Any]], diagnosis: dict[str, Any]) -> str:
    """Ask Gemini to select among safe tools; validate its answer against the allow-list."""
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise HTTPException(status_code=503, detail="Week 7 LLM-only selection needs GEMINI_API_KEY configured in the local .env")
    safe = [c for c in candidates if c.get("safety_gate", {}).get("allowed")]
    if not safe:
        raise HTTPException(status_code=409, detail="No safe candidate actions are available")
    model = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash").strip() or "gemini-2.5-flash"
    allowed = [
        {"action_id": c["action_id"], "target_component": c["target_component"],
         "risk_level": c["risk_level"], "expected_outcome": c["expected_outcome"]}
        for c in safe
    ]
    root = diagnosis.get("root_cause", {})
    prompt = (
        "Choose the single safest candidate action that best addresses this evidence-grounded diagnosis. "
        "Return only JSON with one key action_id. Do not invent tools.\n"
        f"Diagnosis: {json.dumps({'component': root.get('component'), 'cause': root.get('cause'), 'evidence_refs': diagnosis.get('evidence_refs', [])})}\n"
        f"Allowed candidates: {json.dumps(allowed)}"
    )
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    body = json.dumps({
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"responseMimeType": "application/json"},
    }).encode("utf-8")
    req = Request(url, data=body, headers={"Content-Type": "application/json", "x-goog-api-key": api_key})
    try:
        with urlopen(req, timeout=20) as response:
            payload = json.loads(response.read().decode("utf-8"))
        text = payload["candidates"][0]["content"]["parts"][0]["text"]
        selected = json.loads(text).get("action_id")
    except (HTTPError, URLError, TimeoutError, OSError, KeyError, IndexError, ValueError) as error:
        raise HTTPException(status_code=502, detail=f"Gemini action selection failed validation or request: {type(error).__name__}") from error
    allowed_ids = {c["action_id"] for c in safe}
    if selected not in allowed_ids:
        raise HTTPException(status_code=502, detail="Gemini returned an action outside the safety-gate-approved candidate list")
    return selected


def _wilson(successes: int, n: int) -> list[float]:
    if n == 0:
        return [0.0, 1.0]
    z = 1.96
    p = successes / n
    den = 1 + z * z / n
    center = (p + z * z / (2 * n)) / den
    margin = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return [round(max(0.0, center - margin), 4), round(min(1.0, center + margin), 4)]


def compute_week6_7_summary(database_url: str, model_metrics: dict[str, Any] | None = None) -> dict[str, Any]:
    """Summarize comparable completed runs and component-held-out model evaluation."""
    with psycopg.connect(database_url) as connection:
        rows = connection.execute(
            "SELECT run_id, scenario_id_ground_truth, diagnosed_component, policy_mode, chosen_action_id, "
            "outcome_status, actual_mttr_seconds, candidates_json, completed_at "
            "FROM remediation_runs WHERE execution_status = 'completed' "
            "AND outcome_status IN ('success', 'failure') "
            "AND verification_json->>'verification_version' = 'recovery-v2-paced' ORDER BY id ASC"
        ).fetchall()

    grouped: dict[str, list[Any]] = defaultdict(list)
    by_scenario: dict[str, list[Any]] = defaultdict(list)
    for row in rows:
        # Deliberate exploration is an intervention/data-collection mode, not a policy baseline.
        if row[3] != "exploration":
            grouped[row[3]].append(row)
            by_scenario[row[1]].append(row)

    def summarize(items: list[Any]) -> dict[str, Any]:
        n = len(items)
        wins = sum(1 for r in items if r[5] == "success")
        mttrs = [float(r[6]) for r in items if r[5] == "success" and r[6] is not None]
        return {
            "count": n,
            "successes": wins,
            "success_rate": round(wins / n, 4) if n else None,
            "wilson_95_ci": _wilson(wins, n),
            "mean_success_mttr_seconds": round(sum(mttrs) / len(mttrs), 2) if mttrs else None,
        }

    modes = ["week4_naive", "week5_ml", "week6_ucb", "week7_llm_only"]
    comparison = {mode: summarize(grouped.get(mode, [])) for mode in modes}

    # Estimated pseudo-regret, based only on past component/action outcomes.
    # This is explicitly an estimate; it is not counterfactual ground truth.
    history: dict[tuple[str, str], list[int]] = defaultdict(lambda: [0, 0])
    cumulative = 0.0
    regret_timeline: list[dict[str, Any]] = []
    for row in rows:
        run_id, scenario, component, mode, chosen, outcome, _mttr, candidates, completed_at = row
        if mode == "exploration":
            continue
        if mode == "week6_ucb":
            prior_rates = []
            for candidate in candidates or []:
                if candidate.get("safety_gate", {}).get("allowed"):
                    hist_n, hist_wins = history[(component, candidate["action_id"])]
                    if hist_n:
                        prior_rates.append(hist_wins / hist_n)
            chosen_n, chosen_wins = history[(component, chosen)]
            regret = max(0.0, (max(prior_rates) if prior_rates else 0.0) - (chosen_wins / chosen_n if chosen_n else 0.0))
            cumulative += regret
            regret_timeline.append({
                "run_id": run_id,
                "scenario_id": scenario,
                "chosen_action_id": chosen,
                "estimated_instant_regret": round(regret, 4),
                "estimated_cumulative_regret": round(cumulative, 4),
                "prior_component_experiences": sum(v[0] for (comp, _), v in history.items() if comp == component),
                "completed_at": completed_at.isoformat() if completed_at else None,
            })
        history[(component, chosen)][0] += 1
        history[(component, chosen)][1] += int(outcome == "success")

    return {
        "sample_count": len(rows),
        "policy_comparison": comparison,
        "scenario_breakdown": {scenario: summarize(items) for scenario, items in sorted(by_scenario.items())},
        "week6_estimated_regret": {
            "definition": "max prior empirical success rate among safe candidate actions for the diagnosed component minus the chosen action's prior empirical rate; clipped at zero",
            "is_counterfactual": False,
            "timeline": regret_timeline,
            "cumulative_estimated_regret": round(cumulative, 4),
        },
        "held_out_generalization": (model_metrics or {}).get("strict_leave_one_scenario_out"),
        "evaluation_notes": [
            "Policy comparisons are observational unless the same scenarios, run counts, and diagnosis inputs are assigned evenly to each policy.",
            "The UCB confidence interval uses small samples; show sample counts and intervals with every rate.",
            "A true novel-variant generalization claim needs a variant excluded from training and a separate evaluation run.",
        ],
    }


def install_week6_7(app: FastAPI, database_url: str, demo_token: str, get_model_metrics) -> None:
    def verify_demo_token(x_demo_token: str = Header(default="")) -> str:
        if x_demo_token != demo_token:
            raise HTTPException(status_code=401, detail="Missing or invalid demo token")
        return "local-demo-user"

    @app.get("/api/experiences/retrieve")
    @app.get("/api/v1/experiences/retrieve")
    def retrieve_experiences(
        diagnosed_component: str = Query(min_length=1, max_length=50),
        _user: str = Depends(verify_demo_token),
    ):
        allowed = {"api", "database", "cache"}
        component = diagnosed_component.lower()
        if component not in allowed:
            raise HTTPException(status_code=422, detail=f"diagnosed_component must be one of {sorted(allowed)}")
        items = load_action_experiences(database_url, component)
        return {"diagnosed_component": component, "count": len(items), "experiences": items[-50:]}

    @app.get("/api/evaluation/week6-7")
    @app.get("/api/v1/evaluation/week6-7")
    def get_week6_7_evaluation(_user: str = Depends(verify_demo_token)):
        return compute_week6_7_summary(database_url, get_model_metrics())
