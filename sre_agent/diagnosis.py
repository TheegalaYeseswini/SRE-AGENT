"""Deterministic, evidence-grounded diagnosis for the closed fault catalogue."""

from collections.abc import Mapping, Sequence

from .catalogue import ROOT_CAUSES
from .contracts import Diagnosis


class NoDiagnosisEvidence(ValueError):
    """Raised when supplied context does not support a catalogue diagnosis."""


def rule_based_diagnose(
    metrics: Mapping[str, float | int | bool | None], logs: Sequence[str]
) -> Diagnosis:
    """Return an evidence-grounded catalogue diagnosis without treating confidence as calibrated."""
    normalized_logs = [line for line in logs if isinstance(line, str)]
    evidence: list[str] = []

    cpu = metrics.get("cpu_usage_percent")
    if isinstance(cpu, (int, float)) and cpu >= 90:
        evidence.append(f"cpu_usage_percent={cpu}")
    evidence.extend(
        line for line in normalized_logs if "cpu" in line.lower() and "spike" in line.lower()
    )
    if evidence:
        return Diagnosis(root_cause="cpu_spike", confidence=0.5, evidence=evidence[:5])

    memory = metrics.get("memory_usage_percent")
    if isinstance(memory, (int, float)) and memory >= 90:
        evidence.append(f"memory_usage_percent={memory}")
    evidence.extend(
        line
        for line in normalized_logs
        if "oom" in line.lower() or "out of memory" in line.lower() or "memory leak" in line.lower()
    )
    if evidence:
        return Diagnosis(root_cause="memory_leak_oom", confidence=0.5, evidence=evidence[:5])

    waiters = metrics.get("db_pool_waiters")
    if isinstance(waiters, (int, float)) and waiters > 0:
        evidence.append(f"db_pool_waiters={waiters}")
    evidence.extend(
        line
        for line in normalized_logs
        if "connection pool exhausted" in line.lower() or "db pool exhausted" in line.lower()
    )
    if evidence:
        return Diagnosis(root_cause="db_pool_exhaustion", confidence=0.5, evidence=evidence[:5])

    service_up = metrics.get("service_up")
    if service_up is False or service_up == 0:
        evidence.append(f"service_up={service_up}")
    evidence.extend(
        line
        for line in normalized_logs
        if "service crashed" in line.lower() or "process exited" in line.lower()
    )
    if evidence:
        return Diagnosis(root_cause="service_crash", confidence=0.5, evidence=evidence[:5])

    raise NoDiagnosisEvidence(
        f"No supplied evidence supports the closed root-cause catalogue: {sorted(ROOT_CAUSES)}"
    )
