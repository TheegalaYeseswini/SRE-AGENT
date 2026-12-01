import sys
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

import pytest
from fastapi import HTTPException

SERVICE_PATH = Path(__file__).parents[2] / "demo-services" / "app.py"
SPEC = spec_from_file_location("sre_agent_demo_service", SERVICE_PATH)
assert SPEC is not None and SPEC.loader is not None
demo_service = module_from_spec(SPEC)
sys.modules[SPEC.name] = demo_service
SPEC.loader.exec_module(demo_service)
inject_endpoint = next(
    route.endpoint for route in demo_service.app.routes if route.path == "/inject/{scenario}"
)


def test_injector_requires_demo_token_before_starting_a_fault() -> None:
    with pytest.raises(HTTPException) as error:
        inject_endpoint("cpu_spike", demo_service.InjectionRequest(duration_seconds=1))
    assert error.value.status_code == 401


def test_injector_rejects_out_of_catalogue_scenarios() -> None:
    with pytest.raises(HTTPException) as error:
        inject_endpoint(
            "shell_command",
            demo_service.InjectionRequest(duration_seconds=1),
            demo_service.API_TOKEN,
        )
    assert error.value.status_code == 422


def test_injector_rejects_out_of_bounds_resource_requests() -> None:
    with pytest.raises(ValueError):
        demo_service.InjectionRequest(memory_mb=2048)


def test_metrics_export_contains_service_health_and_fault_signals() -> None:
    response = demo_service.metrics()
    output = response.body.decode("utf-8")
    assert "demo_service_up" in output
    assert "demo_cpu_injection_active" in output
    assert "demo_db_pool_waiters" in output
