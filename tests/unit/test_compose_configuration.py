from pathlib import Path

import pytest
import yaml


@pytest.mark.regression_subset
@pytest.mark.regression
def test_dashboard_image_is_not_hidden_by_legacy_bind_mount_anom_007() -> None:
    compose_path = Path(__file__).parents[2] / "week1-sample-app" / "docker-compose.yml"
    compose = yaml.safe_load(compose_path.read_text(encoding="utf-8"))
    frontend = compose["services"]["frontend"]
    mounts = frontend.get("volumes", [])
    assert not any("/usr/share/nginx/html" in str(mount) for mount in mounts)
