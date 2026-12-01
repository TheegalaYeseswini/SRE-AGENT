from pathlib import Path

import pytest
import yaml

from scripts.inject_failure import SCENARIOS, SERVICE_PORTS
from sre_agent.catalogue import ROOT_CAUSES

ROOT = Path(__file__).parents[2]


@pytest.mark.regression
@pytest.mark.regression_subset
def test_injector_cli_and_diagnosis_catalogue_share_four_ground_truth_labels() -> None:
    assert (
        set(SCENARIOS)
        == ROOT_CAUSES
        == {
            "cpu_spike",
            "memory_leak_oom",
            "db_pool_exhaustion",
            "service_crash",
        }
    )


def test_compose_defines_three_demo_services_with_expected_dependencies() -> None:
    compose = yaml.safe_load((ROOT / "week1-sample-app" / "docker-compose.yml").read_text())
    services = compose["services"]
    assert {"checkout-service", "catalog-service", "payment-service"} <= set(services)
    assert "db" in services["checkout-service"]["depends_on"]
    assert set(SERVICE_PORTS) == {"checkout-service", "catalog-service", "payment-service"}


def test_prometheus_scrapes_each_demo_service_and_cadvisor() -> None:
    config = yaml.safe_load(
        (ROOT / "week1-sample-app" / "prometheus" / "prometheus.yml").read_text()
    )
    jobs = {job["job_name"]: job for job in config["scrape_configs"]}
    demo_targets = set(jobs["demo-services"]["static_configs"][0]["targets"])
    assert demo_targets == {"checkout-service:8000", "catalog-service:8000", "payment-service:8000"}
    assert jobs["cadvisor"]["static_configs"][0]["targets"] == ["cadvisor:8080"]


def test_only_executor_mounts_the_docker_socket() -> None:
    compose = yaml.safe_load((ROOT / "week1-sample-app" / "docker-compose.yml").read_text())
    socket_services = {
        name
        for name, service in compose["services"].items()
        if any(
            "/var/run/docker.sock" in str(mount)
            for mount in service.get("volumes", [])
        )
    }
    assert socket_services == {"executor"}
