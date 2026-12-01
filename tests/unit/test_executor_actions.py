from __future__ import annotations

from typing import Any

import pytest

from executor.actions import MANAGED_LABEL, execute_candidate


class FakeContainer:
    def __init__(self, name: str, service: str, labels: dict[str, str] | None = None) -> None:
        self.name = name
        self.removed = False
        merged_labels = {"com.docker.compose.service": service, **(labels or {})}
        self.attrs: dict[str, Any] = {
            "Config": {
                "Image": "demo-service:local",
                "Cmd": ["uvicorn", "app:app"],
                "Entrypoint": None,
                "Env": ["SERVICE_NAME=checkout-service", "DB_POOL_SIZE=4"],
                "Labels": merged_labels,
                "WorkingDir": "/app",
                "User": "",
                "Healthcheck": {"Test": ["CMD", "true"]},
            },
            "HostConfig": {
                "Memory": 536870912,
                "RestartPolicy": {"Name": "unless-stopped"},
                "PortBindings": {},
            },
            "Mounts": [],
            "NetworkSettings": {"Networks": {"demo_default": {}}},
            "State": {"Status": "running", "Health": {"Status": "healthy"}},
        }
        self.restart_count = 0

    @property
    def labels(self) -> dict[str, str]:
        return self.attrs["Config"]["Labels"]

    def reload(self) -> None:
        return None

    def restart(self, timeout: int) -> None:
        assert timeout == 10
        self.restart_count += 1

    def stop(self, timeout: int) -> None:
        assert timeout == 10
        self.attrs["State"]["Status"] = "exited"

    def start(self) -> None:
        self.attrs["State"]["Status"] = "running"

    def remove(self, force: bool = False) -> None:
        assert force
        self.removed = True

    def rename(self, name: str) -> None:
        self.name = name


class FakeNetwork:
    def connect(self, container: FakeContainer, aliases: list[str]) -> None:
        assert aliases == ["checkout-service"]


class FakeNetworks:
    def get(self, name: str) -> FakeNetwork:
        assert name == "demo_default"
        return FakeNetwork()


class FakeContainers:
    def __init__(self, service: str = "checkout-service") -> None:
        self.items = [FakeContainer(f"project-{service}-1", service)]

    def list(self, all: bool, filters: dict[str, str]) -> list[FakeContainer]:
        assert all
        label = filters["label"].split("=", 1)[1]
        return [
            container
            for container in self.items
            if not container.removed and container.labels["com.docker.compose.service"] == label
        ]

    def create(self, **kwargs: Any) -> FakeContainer:
        labels = dict(kwargs["labels"])
        service = labels["com.docker.compose.service"]
        container = FakeContainer(kwargs["name"], service, labels)
        container.attrs["Config"]["Image"] = kwargs["image"]
        container.attrs["Config"]["Env"] = [
            f"{key}={value}" for key, value in kwargs["environment"].items()
        ]
        container.attrs["HostConfig"]["Memory"] = kwargs["mem_limit"]
        self.items.append(container)
        return container


class FakeDocker:
    def __init__(self) -> None:
        self.containers = FakeContainers()
        self.networks = FakeNetworks()


def candidate(action: str, **parameters: Any) -> dict[str, Any]:
    return {
        "action": action,
        "service": "checkout-service",
        "predicted_success": 0.5,
        **parameters,
    }


def test_restart_is_applied_to_only_the_catalogued_compose_service() -> None:
    client = FakeDocker()
    result = execute_candidate(client, candidate("restart_service"))
    assert result == client.containers.items
    assert result[0].restart_count == 1


def test_scale_up_adds_managed_replica_and_scale_down_removes_it() -> None:
    client = FakeDocker()
    scaled = execute_candidate(client, candidate("scale_to_n", replicas=2))
    assert len(scaled) == 2
    managed = next(container for container in scaled if container.labels.get(MANAGED_LABEL))
    assert managed.attrs["State"]["Status"] == "running"

    restored = execute_candidate(client, candidate("scale_to_n", replicas=1))
    assert len(restored) == 1
    assert managed.removed


def test_config_change_recreates_checkout_with_updated_pool_size() -> None:
    client = FakeDocker()
    original = client.containers.items[0]
    result = execute_candidate(
        client,
        candidate("set_config_and_recreate", config_key="db_pool_size", config_value=12),
    )
    assert len(result) == 1
    assert original.removed
    assert "DB_POOL_SIZE=12" in result[0].attrs["Config"]["Env"]


def test_executor_revalidates_action_before_accessing_docker() -> None:
    client = FakeDocker()
    with pytest.raises(ValueError):
        execute_candidate(client, candidate("run_shell"))
    assert len(client.containers.items) == 1
