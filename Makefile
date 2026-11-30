.PHONY: test smoke demo install-test

test:
	python -m pytest tests

smoke:
	python -m pytest -m "smoke or regression_subset"

demo:
	docker compose -f week1-sample-app/docker-compose.yml up -d --wait --wait-timeout 120
	python -m pytest -m "smoke or regression_subset"
	@echo "Compose is ready. Follow docs/testing/ACCEPTANCE.md for human demo steps."

install-test:
	bash scripts/install_test.sh
