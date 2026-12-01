"""Idempotent Docker SDK actions restricted to configured Compose demo services."""

from __future__ import annotations

import time
import uuid
from collections.abc import Mapping
from typing import Any, cast

from sre_agent.remediation import RemediationCandidate, parse_candidate

MANAGED_LABEL = "sre_agent.managed_replica"


def _service_containers(client: Any, service: str) -> list[Any]:
    return cast(
        list[Any],
        client.containers.list(
            all=True, filters={"label": f"com.docker.compose.service={service}"}
        ),
    )


def _port_bindings(attrs: Mapping[str, Any]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for port, bindings in attrs.get("HostConfig", {}).get("PortBindings", {}).items():
        if not bindings:
            continue
        binding = bindings[0]
        result[port] = (binding.get("HostIp") or "127.0.0.1", int(binding["HostPort"]))
    return result


def _mounts(attrs: Mapping[str, Any]) -> dict[str, dict[str, str]]:
    result: dict[str, dict[str, str]] = {}
    for mount in attrs.get("Mounts", []):
        if mount.get("Source") and mount.get("Destination"):
            result[mount["Source"]] = {
                "bind": mount["Destination"],
                "mode": "rw" if mount.get("RW", True) else "ro",
            }
    return result


def _environment(attrs: Mapping[str, Any]) -> dict[str, str]:
    values = attrs.get("Config", {}).get("Env", [])
    return dict(value.split("=", 1) for value in values if "=" in value)


def _create_replacement(
    client: Any,
    old: Any,
    environment: dict[str, str],
    *,
    publish_ports: bool,
    managed_replica: bool,
) -> Any:
    attrs = old.attrs
    config = attrs["Config"]
    service = config["Labels"]["com.docker.compose.service"]
    replacement_name = f"sre-agent-{service}-{uuid.uuid4().hex[:10]}"
    labels = dict(config.get("Labels") or {})
    if managed_replica:
        labels[MANAGED_LABEL] = "true"
    options: dict[str, Any] = {
        "image": config["Image"],
        "command": config.get("Cmd"),
        "entrypoint": config.get("Entrypoint"),
        "environment": environment,
        "labels": labels,
        "name": replacement_name,
        "detach": True,
        "working_dir": config.get("WorkingDir") or None,
        "user": config.get("User") or None,
        "volumes": _mounts(attrs),
        "mem_limit": attrs.get("HostConfig", {}).get("Memory") or None,
        "restart_policy": attrs.get("HostConfig", {}).get("RestartPolicy") or None,
        "healthcheck": config.get("Healthcheck"),
    }
    if publish_ports:
        options["ports"] = _port_bindings(attrs)
    container = client.containers.create(**options)
    try:
        networks = attrs.get("NetworkSettings", {}).get("Networks", {})
        if not networks:
            raise RuntimeError(f"Compose service {service} has no Docker network")
        for network_name in networks:
            client.networks.get(network_name).connect(container, aliases=[service])
        container.start()
        if not wait_until_healthy(client, [container], timeout_seconds=60):
            raise RuntimeError(f"replacement container for {service} did not become healthy")
        return container
    except Exception:
        container.remove(force=True)
        raise


def wait_until_healthy(client: Any, containers: list[Any], timeout_seconds: int) -> bool:
    """Wait for every container's configured health check; use running if absent."""
    deadline = time.monotonic() + timeout_seconds
    while time.monotonic() < deadline:
        all_healthy = True
        for container in containers:
            container.reload()
            state = container.attrs.get("State", {})
            health = state.get("Health", {}).get("Status")
            if state.get("Status") != "running" or health in {"starting", "unhealthy"}:
                all_healthy = False
                break
        if all_healthy:
            return True
        time.sleep(0.5)
    return False


def _restart(client: Any, service: str) -> list[Any]:
    containers = _service_containers(client, service)
    if not containers:
        raise RuntimeError(f"no Compose containers found for {service}")
    for container in containers:
        container.restart(timeout=10)
    return containers


def _scale(client: Any, service: str, replicas: int) -> list[Any]:
    containers = _service_containers(client, service)
    if not containers:
        raise RuntimeError(f"no Compose containers found for {service}")
    managed = [c for c in containers if c.labels.get(MANAGED_LABEL) == "true"]
    base = next((c for c in containers if c not in managed), containers[0])
    count = len(containers)
    if count > replicas:
        for container in sorted(managed, key=lambda item: item.name, reverse=True)[
            : count - replicas
        ]:
            container.remove(force=True)
    elif count < replicas:
        created: list[Any] = []
        try:
            for _ in range(replicas - count):
                clone = _create_replacement(
                    client,
                    base,
                    _environment(base.attrs),
                    publish_ports=False,
                    managed_replica=True,
                )
                created.append(clone)
        except Exception:
            for container in created:
                container.remove(force=True)
            raise
    result = _service_containers(client, service)
    if len(result) != replicas:
        raise RuntimeError(f"could not scale {service} to {replicas} replicas")
    return result


def _recreate_with_config(
    client: Any, service: str, config_key: str, config_value: int
) -> list[Any]:
    if config_key != "db_pool_size" or service != "checkout-service":
        raise ValueError("only checkout-service db_pool_size can be changed")
    containers = _service_containers(client, service)
    if not containers:
        raise RuntimeError(f"no Compose containers found for {service}")
    replaced: list[Any] = []
    for old in containers:
        old.reload()
        old.stop(timeout=10)
        environment = _environment(old.attrs)
        environment["DB_POOL_SIZE"] = str(config_value)
        try:
            new = _create_replacement(
                client,
                old,
                environment,
                publish_ports=MANAGED_LABEL not in old.labels,
                managed_replica=old.labels.get(MANAGED_LABEL) == "true",
            )
        except Exception:
            old.start()
            for container in replaced:
                container.remove(force=True)
            raise
        old.remove(force=True)
        new.rename(old.name)
        replaced.append(new)
    return replaced


def execute_candidate(client: Any, payload: object) -> list[Any]:
    """Validate the candidate again at the socket boundary, then apply its action."""
    candidate: RemediationCandidate = parse_candidate(payload)
    if candidate.action == "restart_service":
        return _restart(client, candidate.service)
    if candidate.action == "scale_to_n":
        if candidate.replicas is None:
            raise ValueError("scale_to_n requires a replica count")
        return _scale(client, candidate.service, candidate.replicas)
    if candidate.action == "set_config_and_recreate":
        if candidate.config_key is None or candidate.config_value is None:
            raise ValueError("set_config_and_recreate requires a validated configuration value")
        return _recreate_with_config(
            client, candidate.service, candidate.config_key, candidate.config_value
        )
    raise ValueError("action is outside the closed executor allow-list")
