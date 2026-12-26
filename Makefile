# Single entry point for routine commands, so local runs and CI use the same flags.
# Tools and versions: pyproject.toml, uv.lock and .python-version.

# Fails instead of updating the lockfile (ADR-0006).
RUN := uv run --locked

.PHONY: install format lint typecheck test-unit test-integration test-cov qa security run-local image hooks \
        committee story-create story-import story-sync story-state meeting obs-up obs-check script-tests

# Private governance tooling (ADR-0011, ADR-0012). The location and the command of each capability
# come from the git-ignored .governance.mk (documentation/process/GOVERNANCE_TOOLING.md).
OP_PROJECT ?= mcp-factory
-include .governance.mk
export OP_PROJECT GOV_DIR GOV_OBS_CHECK GOV_COMMITTEE GOV_STORY_CREATE GOV_STORY_IMPORT GOV_STORY_SYNC GOV_STORY_STATE GOV_MEETING
# The governance scripts read the tracker project from OPENPROJECT_PROJECT.
export OPENPROJECT_PROJECT := $(OP_PROJECT)

install:
	uv sync --locked

format:
	$(RUN) ruff check --fix
	$(RUN) ruff format

lint:
	$(RUN) ruff check
	$(RUN) ruff format --check
	$(RUN) lint-imports

typecheck:
	$(RUN) mypy

test-unit:
	$(RUN) pytest -m "not integration"

test-integration:
	@$(RUN) pytest -m integration; code=$$?; \
	if [ $$code -eq 5 ]; then echo "event=no_integration_test tolerated_until=CVN-N016-EA-S05"; else exit $$code; fi

test-cov:
	$(RUN) pytest -m "not integration" --cov --cov-report=term --cov-report=lcov:coverage/lcov.info

qa: format lint typecheck test-unit

security:
	uv audit --locked --preview-features audit-command
	pre-commit run detect-secrets --all-files

# Reads .env. Needs a collector: without one the server exits (observability/README.md).
run-local:
	CONNECTOR="$${CONNECTOR:?CONNECTOR required}" BUILD_SHA="$$(git rev-parse HEAD)" $(RUN) --env-file .env python -m connectors.main

image:
	docker build --build-arg CONNECTOR="$${CONNECTOR:?CONNECTOR required}" -t "mcp-$$CONNECTOR:local" .

hooks:
	pre-commit install

# --- Governance (owner's machine only). Arguments through ARGS="...".

committee:
	@scripts/gov.sh committee $(ARGS)

story-create:
	@scripts/gov.sh story-create $(ARGS)

# Links an existing GitHub issue (Story or Epic) to a new work package.
story-import:
	@scripts/gov.sh story-import $(ARGS)

# Synchronises work package fields (for example the version) with the repository.
story-sync:
	@scripts/gov.sh story-sync $(ARGS)

story-state:
	@scripts/gov.sh story-state $(ARGS)

meeting:
	@scripts/gov.sh meeting $(ARGS)

# Tests of the repository scripts (standard library only).
script-tests:
	python3 -m unittest discover -s scripts/tests -t .

# --- Observability (ADR-0013)

# Local chain for development: collector, Loki, Grafana. The compose file is delivered by a Story.
obs-up:
	@test -f observability/dev/compose.yaml || { echo "event=obs_up_refused reason=observability/dev/compose.yaml_missing"; exit 1; }
	docker compose -f observability/dev/compose.yaml up -d

# Governance probe: one event over OTLP, read back from Loki with the probe id. Non-zero exit = no run.
obs-check:
	@scripts/gov.sh obs-check
