import psycopg

import os

DB = os.environ["DATABASE_URL"]


def propose(client, fault="database_unavailable", mode="week4_naive"):
    assert client.put(f"/_test/faults/{fault}").status_code == 200
    client.get("/api/summary")
    r = client.post("/api/remediation/propose", json={"policy_mode": mode, "use_live_llm": False})
    assert r.status_code == 200, r.text
    return r.json()


def test_auth_required(server):
    import httpx

    assert httpx.post(f"{server}/api/remediation/propose", json={}).status_code == 401
    assert httpx.put(f"{server}/_test/faults/api_latency").status_code == 401


def test_approval_is_off_by_default_and_run_stays_executable(client):
    prop = propose(client)
    rid = prop["remediation_id"]
    r = client.post("/api/remediation/execute", json={"remediation_id": rid}).json()
    assert r["execution_status"] == "rejected_by_operator"
    assert r["outcome_status"] == "not_executed"
    ok = client.post("/api/remediation/execute", json={"remediation_id": rid, "approve_human_gate": True})
    assert ok.status_code == 200
    assert ok.json()["outcome_status"] == "success"


def test_r3_and_unknown_actions_blocked_without_mutating_proposal(client):
    prop = propose(client)
    rid = prop["remediation_id"]
    original = prop["recommended_action"]["action_id"]
    for bad in ("drop_and_recreate_public_schema", "rm_rf"):
        r = client.post("/api/remediation/execute", json={"remediation_id": rid, "action_id": bad, "approve_human_gate": True}).json()
        assert r["execution_status"] == "blocked_by_safety_gate"
        assert r["outcome_status"] == "not_executed"
    with psycopg.connect(DB) as c:
        row = c.execute("SELECT chosen_action_id, execution_status, outcome_status FROM remediation_runs WHERE remediation_id=%s", (rid,)).fetchone()
    assert row == (original, "awaiting_execution", "pending")
    ok = client.post("/api/remediation/execute", json={"remediation_id": rid, "approve_human_gate": True})
    assert ok.status_code == 200 and ok.json()["action_id"] == original


def test_cannot_execute_twice_and_no_duplicate_training_rows(client):
    rid = propose(client)["remediation_id"]
    body = {"remediation_id": rid, "approve_human_gate": True}
    assert client.post("/api/remediation/execute", json=body).status_code == 200
    assert client.post("/api/remediation/execute", json=body).status_code == 409
    with psycopg.connect(DB) as c:
        n = c.execute("SELECT count(*) FROM experience_records WHERE record->>'experience_id' = %s", (f"exp-{rid}",)).fetchone()[0]
    assert n == 1


def test_verification_uses_real_probes(client):
    rid = propose(client)["remediation_id"]
    good = client.post("/api/remediation/execute", json={"remediation_id": rid, "approve_human_gate": True}).json()
    v = good["verification"]
    assert good["outcome_status"] == "success" and v["check_name"] == "20_real_http_probes"
    assert v["verification_version"] == "recovery-v2-paced"
    assert v["synthetic_requests_run"] == 20 and v["successful_requests"] == 20
    assert good["actual_mttr_seconds"] is not None and good["actual_mttr_seconds"] >= 0
    assert v["measured_p95_latency_seconds"] != 0.025  # not the old hard-coded constant

    rid2 = propose(client)["remediation_id"]
    wrong = client.post("/api/remediation/execute", json={"remediation_id": rid2, "action_id": "restore_cache_connection", "approve_human_gate": True}).json()
    assert wrong["outcome_status"] == "failure"
    assert wrong["verification"]["http_5xx_count"] == 20
    assert wrong["actual_mttr_seconds"] is None


def test_feature_vector_has_no_ground_truth():
    from week4_5 import FEATURE_NAMES, build_action_feature_vector

    feats = {"log_db_error_present": 1.0, "prom_api_5xx_per_second": 0.3}
    vec = build_action_feature_vector(feats, "database", "restore_database_connection")
    assert len(vec) == len(FEATURE_NAMES)
    assert not any("scenario" in n or "fault" in n for n in FEATURE_NAMES)
    assert vec[-1] == 1.0
    assert build_action_feature_vector(feats, "database", "restore_cache_connection")[-1] == 0.0


def test_suite_training_reports_held_out_metrics_and_model_restores(client):
    r = client.post("/api/evaluation/run-week4-5-suite", json={"baseline_runs_per_scenario": 2, "ml_runs_per_scenario": 1, "exploration_runs_per_scenario": 2})
    assert r.status_code == 200, r.text
    m = r.json()["model_metrics"]
    assert m["evaluation_method"].startswith("stratified_")
    assert "strict_leave_one_scenario_out" in m and "ablation_without_evidence_match_feature" in m
    assert "train_set_metrics" in m
    summary = r.json()["week4_5_summary"]
    assert summary["exploration_runs_excluded_from_baseline"]["count"] >= 8
    assert summary["week4_naive_baseline"]["count"] >= 8

    import week4_5

    probe = {"extracted_features": {"log_db_error_present": 1.0}, "diagnosed_component": "database",
             "candidate_actions": ["restore_database_connection", "restore_cache_connection"]}
    before = client.post("/api/predict", json=probe).json()["predictions"]
    week4_5.ACTIVE_ML_MODEL.update(trained=False, classifier=None, mttr_regressor=None)
    assert week4_5.restore_latest_model(DB) is True
    after = client.post("/api/predict", json=probe).json()["predictions"]
    assert [p["predicted_success_probability"] for p in before] == [p["predicted_success_probability"] for p in after]


def test_unreachable_service_gives_inconclusive_not_invented_result(client, monkeypatch):
    import week4_5

    rid = propose(client)["remediation_id"]
    monkeypatch.setattr(week4_5, "SELF_BASE_URL", "http://127.0.0.1:1")
    r = client.post("/api/remediation/execute", json={"remediation_id": rid, "approve_human_gate": True}).json()
    assert r["outcome_status"] == "inconclusive"
    assert r["verification"]["reason"].startswith("probe_unavailable")
    assert r["actual_mttr_seconds"] is None
