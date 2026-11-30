import pytest

from sre_agent.catalogue import ROOT_CAUSES
from sre_agent.diagnosis import NoDiagnosisEvidence, rule_based_diagnose


def test_failure_catalogue_is_closed():
    assert ROOT_CAUSES == {"cpu_spike", "memory_leak_oom", "db_pool_exhaustion", "service_crash"}


@pytest.mark.parametrize(
    "metrics,logs,expected,evidence",
    [
        ({"cpu_usage_percent": 90}, [], "cpu_spike", "cpu_usage_percent=90"),
        ({"memory_usage_percent": 91}, [], "memory_leak_oom", "memory_usage_percent=91"),
        ({"db_pool_waiters": 1}, [], "db_pool_exhaustion", "db_pool_waiters=1"),
        ({"service_up": False}, [], "service_crash", "service_up=False"),
        ({}, ["worker saw a CPU spike at 99%"], "cpu_spike", "worker saw a CPU spike at 99%"),
        (
            {},
            ["database connection pool exhausted"],
            "db_pool_exhaustion",
            "database connection pool exhausted",
        ),
    ],
)
def test_rule_diagnosis_returns_catalogue_cause_and_context_evidence(
    metrics, logs, expected, evidence
):
    diagnosis = rule_based_diagnose(metrics, logs)
    assert diagnosis.root_cause == expected
    assert evidence in diagnosis.evidence
    assert 0 <= diagnosis.confidence <= 1


def test_unknown_or_empty_context_is_not_guessed():
    with pytest.raises(NoDiagnosisEvidence):
        rule_based_diagnose({}, ["nothing relevant here"])


def test_non_string_log_entries_are_ignored():
    diagnosis = rule_based_diagnose({"service_up": 0}, [None, "process exited with code 1"])
    assert diagnosis.root_cause == "service_crash"
    assert diagnosis.evidence == ["service_up=0", "process exited with code 1"]
