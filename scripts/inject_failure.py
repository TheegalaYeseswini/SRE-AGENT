"""Trigger a labelled demo-service fault over its local HTTP injector endpoint."""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

SCENARIOS = ("cpu_spike", "memory_leak_oom", "db_pool_exhaustion", "service_crash")
SERVICE_PORTS = {
    "checkout-service": 8081,
    "catalog-service": 8082,
    "payment-service": 8083,
}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scenario", choices=SCENARIOS)
    parser.add_argument("--service", choices=SERVICE_PORTS, default="checkout-service")
    parser.add_argument("--duration", type=int, choices=range(1, 61), default=20)
    parser.add_argument("--memory-mb", type=int, choices=range(16, 1025), default=768)
    args = parser.parse_args()
    if args.scenario == "db_pool_exhaustion" and args.service != "checkout-service":
        parser.error("db_pool_exhaustion requires --service checkout-service")

    service_url = f"http://127.0.0.1:{SERVICE_PORTS[args.service]}"
    try:
        with urlopen(f"{service_url}/health", timeout=2):  # nosec B310
            pass
    except URLError as error:
        raise RuntimeError(f"{args.service} is not healthy before injection") from error

    payload = json.dumps({"duration_seconds": args.duration, "memory_mb": args.memory_mb}).encode(
        "utf-8"
    )
    request = Request(
        f"{service_url}/inject/{args.scenario}",
        data=payload,
        headers={
            "Content-Type": "application/json",
            "X-Demo-Token": os.environ.get("DEMO_API_TOKEN", "local-dev-token"),
        },
        method="POST",
    )
    try:
        # The URL is built from a fixed loopback host and a closed port map.
        with urlopen(request, timeout=5) as response:  # nosec B310
            result = json.loads(response.read().decode("utf-8"))
    except URLError as error:
        raise RuntimeError("Injector request failed before acceptance was confirmed") from error
    if result.get("ground_truth") != args.scenario or result.get("service") != args.service:
        raise RuntimeError("Injector response did not match the requested service and label")
    print(json.dumps(result))
    if args.scenario in {"memory_leak_oom", "service_crash"}:
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline:
            try:
                with urlopen(f"{service_url}/health", timeout=1):  # nosec B310
                    pass
            except HTTPError:
                pass
            except URLError:
                print(f"Confirmed {args.scenario}: service stopped responding")
                return 0
            time.sleep(0.5)
        raise RuntimeError(f"{args.scenario} was requested but service failure was not observed")
    print(f"Ground-truth label: {args.scenario}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
