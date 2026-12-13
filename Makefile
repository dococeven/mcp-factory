# Single entry point for routine commands, so local runs and CI use the same flags.
# The npm scripts are created by the bootstrap Story.

.PHONY: install format lint typecheck test-unit test-integration test-cov qa security run-local image hooks \
        pre-commit-available \
        op-create-story op-transition op-transition-dry committee committee-meeting obs-up obs-check

# Private governance tooling (ADR-0011, ADR-0012). .governance.mk is git-ignored and defines
# GOVERNANCE_HOME and GOVERNANCE_PYTHON. See documentation/process/GOVERNANCE_TOOLING.md.
-include .governance.mk
export GOVERNANCE_HOME GOVERNANCE_PYTHON
OP_PROJECT ?= mcp-factory
export OPENPROJECT_PROJECT := $(OP_PROJECT)

install:
	npm ci --ignore-scripts

format:
	npm run format

lint:
	npm run lint

typecheck:
	npm run typecheck

test-unit:
	npm run test:unit

test-integration:
	npm run test:integration

test-cov:
	npm run test:cov

qa: format lint typecheck test-unit

security: pre-commit-available
	npm audit --audit-level=high
	pre-commit run detect-secrets --all-files

run-local:
	npm run dev:fake

image:
	docker build --build-arg CONNECTOR="$${CONNECTOR:?CONNECTOR required}" -t "mcp-$$CONNECTOR:local" .

hooks: pre-commit-available
	pre-commit install

# pre-commit is a tool of the developer's machine, not an npm dependency (ADR-0006). Fail with the
# reason and the way out instead of make's bare "No such file or directory".
pre-commit-available:
	@command -v pre-commit >/dev/null 2>&1 || { \
		echo "event=make_refused reason=pre_commit_not_installed" >&2; \
		echo "Install pre-commit (https://pre-commit.com/#install), for example 'brew install pre-commit' or 'pipx install pre-commit', then rerun this target." >&2; \
		exit 1; }

# --- Governance (owner's machine only; variables are passed on the command line and read from the
# --- environment by the recipe, so quotes in QUESTION / VERDICT / EVIDENCE are safe)

op-create-story:
	@: "$${CVN_ID:?CVN_ID required}" "$${TITLE:?TITLE required}"
	@scripts/gov.sh create_story.py --cvn-id "$$CVN_ID" --title "$$TITLE" \
		--gh-repo "$$(gh repo view --json nameWithOwner -q .nameWithOwner)" \
		$${PARENT:+--parent-cvn-id "$$PARENT"} $${BODY_FILE:+--body-file "$$BODY_FILE"} $${DRY:+--dry-run}

op-transition:
	@: "$${WP:?WP required}" "$${TO:?TO required}" "$${VERDICT:?VERDICT required}" "$${EVIDENCE:?EVIDENCE required}"
	@scripts/gov.sh op_story_transition.py --wp "$$WP" --to "$$TO" --verdict "$$VERDICT" --evidence "$$EVIDENCE" \
		$${CVN_ID:+--cvn-id "$$CVN_ID"}

op-transition-dry:
	@: "$${WP:?WP required}" "$${TO:?TO required}" "$${VERDICT:?VERDICT required}" "$${EVIDENCE:?EVIDENCE required}"
	@scripts/gov.sh op_story_transition.py --wp "$$WP" --to "$$TO" --verdict "$$VERDICT" --evidence "$$EVIDENCE" \
		$${CVN_ID:+--cvn-id "$$CVN_ID"} --dry-run

committee:
	@: "$${ARTIFACT:?ARTIFACT required}" "$${QUESTION:?QUESTION required}" "$${TYPE:?TYPE required (plan_review|pr_review)}" "$${ISSUE:?ISSUE required (#n)}"
	@scripts/gov.sh expert_committee.py --artifact "$$(realpath "$$ARTIFACT")" --question "$$QUESTION" \
		--session-type "$$TYPE" --issue "$$ISSUE" $${EXPERTS:+--experts "$$EXPERTS"} $${DRY:+--dry-run}

# SESSION is the session file path relative to the governance checkout, as printed after <governance>/
committee-meeting:
	@: "$${SESSION:?SESSION required}" "$${WP:?WP required}"
	@scripts/gov.sh op_save_committee_as_meeting.py --session "$$GOVERNANCE_HOME/$$SESSION" --linked-wp "$$WP" \
		--project-identifier "$(OP_PROJECT)"

# --- Observability (ADR-0013)

# Local chain for development: collector, Loki, Grafana. The compose file is delivered by a Story.
obs-up:
	@test -f observability/dev/compose.yaml || { echo "event=obs_up_refused reason=observability/dev/compose.yaml_missing"; exit 1; }
	docker compose -f observability/dev/compose.yaml up -d

# End-to-end probe: emits one event over OTLP and reads it back from Loki. Non-zero exit = no run.
obs-check:
	@scripts/gov.sh obs_check.py --service "mcp-$${CONNECTOR:-factory}"
