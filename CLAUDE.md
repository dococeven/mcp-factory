# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this project is

**mcp-factory** produces small, self-hosted **remote MCP servers** ("connectors") that let Claude use the owner's applications through each vendor's official API. One shared core, one package and one container per connector (ADR-0014). Each connector is delivered by an Epic; **Zotero is the first**. Connectors are deployed on the owner's Kubernetes cluster, in an isolated namespace (ADR-0015). Factory design: `documentation/design/factory.md`. Connector designs: `documentation/connectors/<name>/design.md`.

**This repository is public.** Never commit a secret, a real hostname, a tailnet name, an account identifier, an API key or a token (ADR-0009).

## Python environment

- All code is Python (ADR-0000). The version is pinned in `.python-version` (3.14.11) and installed by uv; the uv version is pinned in `pyproject.toml` (0.14.0). Shell is allowed only for the short scripts in `scripts/` and for CI steps.
- Toolchain, all configured in `pyproject.toml`: Ruff (lint and format), mypy (strict), pytest (strict mode), import-linter (ADR-0014 import boundaries). Ruff also enforces ADR-0007 (no swallowed exception) and ADR-0008 (no `print`).
- Install with `make install` only (`uv sync --locked`). Never `uv add` or `pip install` without an approved plan (ADR-0006). `scripts/check_pins.py` refuses anything but exact versions.
- Import from the repository root: `from core.x import y`. Every folder has an `__init__.py`, and `importlib` is banned: a folder without that file, like a dynamic import, escapes the import boundaries.
- `scripts/` runs with the system Python and the standard library only, outside Ruff and mypy.

## Common commands

All routine actions go through the Makefile so that local runs and CI use the same flags.

```bash
make install        # uv sync --locked
make format         # Ruff: fixes and formatting (write)
make lint           # Ruff check, format check, import boundaries (CI-exact flags)
make typecheck      # mypy, strict
make test-unit      # fast unit tests, mocked upstreams, no network
make test-cov       # unit tests with coverage
make qa             # format + lint + typecheck + test-unit
make security       # uv audit + secret scan
make run-local CONNECTOR=dummy    # one connector with .env; exits if no collector answers
make image CONNECTOR=zotero       # build that connector's container image
make obs-up         # local observability chain (collector, Loki, Grafana)
make obs-check      # fails unless the chain answers end to end

# Governance (owner's machine; see documentation/process/GOVERNANCE_TOOLING.md)
make story-create ARGS="..."    # skill create-story
make story-state ARGS="..."     # skill story-advance
make committee ARGS="..."       # skill committee-review
make meeting ARGS="..."         # skill committee-review
make script-tests               # tests of scripts/ (standard library only)
```

Keep this section current. `make run-local` uses the owner's collector until `make obs-up` is delivered (`observability/README.md`); `make test-integration` passes with no tests until S05.

### Test tiers

| Tier | Selected by | Budget |
|---|---|---|
| **fast** (PR-blocking) | `test_*.py` without a marker | under 1 min |
| **medium** (PR + nightly) | marker `integration` (fake upstream server in-process) | under 5 min |
| **operator-driven** | `post-deploy smoke` in the runbook | n/a |

No test may call a real vendor API or need a real credential.

## Architecture

```
Claude (Anthropic servers) ──HTTPS 443──▶ cluster ingress ──HTTP──▶ mcp-<connector> ──HTTPS──▶ vendor API
                                                                      │
                                                                      └─OTLP─▶ collector ─▶ Loki ─▶ Grafana
```

```text
core/                        everything that is not vendor-specific; never imports from connectors/
├── auth/                    pluggable authentication: token and oauth (resource server) modes
├── config/                  environment loading and validation, fail-fast
├── observability/           OpenTelemetry setup, log_event, export health, fail-closed gate (ADR-0013)
├── http/                    upstream fetch: allowed hosts, request queue, back-off, error mapping
├── server/                  connector manifest, tool wrapper, MCP endpoint at /mcp, start-up and shutdown
└── testing/                 test harness, contract tests run against every connector (fake upstream: S05)
connectors/
├── main.py                  process entry point: loads the connector named by CONNECTOR
├── registry.py              one function per connector, with its import inside
├── dummy/                   permanent reference connector, no vendor
└── <name>/                  one package per connector, delivered by an Epic
    ├── connector.py         manifest: name, tools, required configuration, upstream hosts
    ├── client/              vendor client on top of core/http. No MCP types here.
    ├── tools/               one file per tool: input schema, client call, compact result
    └── tests/
templates/connector/         starting point for a new connector
deploy/chart/                generic Helm chart: no host name, no secret, no default for private values
documentation/connectors/<name>/design.md
```

Rules: `core/` never imports from `connectors/`; a connector never imports from another connector and contains no authentication, telemetry, configuration-loading or server code. One process loads one connector and receives only its credentials. Tools are named `<connector>_<verb>_<object>` (for example `zotero_search_items`); one tool = one file = one test file. The observability service name is `mcp-<connector>`.

### Adding a connector

A new Epic. Copy `templates/connector/`, write `documentation/connectors/<name>/design.md` (vendor documentation cited and dated), register the connector, implement client and tools. No change to `core/` should be needed; if one is, it is its own Story with its own committee review.

## Git

- Never add `Co-Authored-By` or any co-author to commit messages.
- Never push to `main`. Always a branch and a PR. Squash merge only.
- Branches: `feat/<story-id>-<slug>`, `fix/<story-id>-<slug>`, `docs/<slug>`, `chore/<slug>`.
- Commit and PR titles: conventional commits (`feat:`, `fix:`, `docs:`, `refactor:`, `test:`, `chore:`, `ci:`, `build:`), with the Story id in parentheses: `feat(CVN-N<nnn>-E<x>-S<nn>): add zotero_search_items`.

## ADR (Architecture Decision Records)

ADRs live in `documentation/adr/`, one file each, indexed in `documentation/adr/index.md`. That folder is the source of truth. Each ADR defines invariants that must NEVER be violated. New ADRs use `documentation/templates/TEMPLATE_adr.md` and are written in English (ADR-0001).

**Before any PR**, read the index. The most structural ones:

- **ADR-0000** — all code is written in Python; no TypeScript, JavaScript or Node.js file (checked by CI).
- **ADR-0002** — a connector talks only to its vendor's official API; no third-party client or MCP package.
- **ADR-0004** — authentication is mandatory; the server refuses to start without an auth mode. No open mode.
- **ADR-0005** — every connector is read-only first; write tools only on explicit request; deletion is never implemented.
- **ADR-0006** — minimal, exact-pinned dependencies; no publishing or release automation; Actions pinned by commit SHA.
- **ADR-0007** — no silent fallback: invalid config, unexpected API shape or missing permission fails loudly.
- **ADR-0008** — structured logs `event=<name> key=value`; no `print` in `core/` or `connectors/`; secrets and library content never logged.
- **ADR-0009** — public repository hygiene: no secret, hostname or personal identifier, anywhere, ever.
- **ADR-0010** — the development process below is mandatory.
- **ADR-0011** — OpenProject is the orchestrator; this repository holds identifiers only (Story id, `wp#<n>`): never its address, a link to it, or a credential.
- **ADR-0012** — the expert committee reviews plans and sensitive PRs; only verdict, session id and blockers are written here.
- **ADR-0015** — connectors run on the owner's Kubernetes cluster in a dedicated, network-isolated namespace; generic chart here, values and image build on the private side. Supersedes ADR-0003.
- **ADR-0014** — a factory: shared `core/`, one package and one container per connector; one Epic per connector.
- **ADR-0018** — tool inputs use Pydantic, derived from `ToolInput`: strict, unknown fields refused at every level.
- **ADR-0013** — no run without the full observability chain (OpenTelemetry → collector → Loki → Grafana): start-up, runtime, deployment and skills all fail closed.

When in doubt, read the ADR BEFORE implementing.

## Development process (mandatory)

Every change to the code follows this process. No exception. Never push directly to `main`.

**OpenProject is the orchestrator of the project** (ADR-0011): every development activity starts by selecting a Story in the active version, and ends by closing that Story. Full workflow: `documentation/process/STORY_WORKFLOW.md`. Tooling and what may be written in this public repository: `documentation/process/GOVERNANCE_TOOLING.md`.

### 0. Pick a Story in OpenProject

The owner picks a Story in an open version whose dates cover the current period. Its `cvn_id` (`CVN-N<nnn>-E<x>-S<nn>`) and work package number (`wp#<n>`) are referenced in the branch, the GitHub issue and the PR. One Story `In progress` at a time. No Story selected = no code. Pulling from the `Backlog` version needs a written justification on the work package.

### 1. Issue

Open (or reuse) the GitHub issue for the Story, created with the Story by the skill `create-story`. The title starts with the `cvn_id`. No code without an issue.

### 2. Plan

Write a plan dossier from `documentation/templates/TEMPLATE_plan_dossier.md` under `documentation/reviews/YYYY-MM-DD-<cvn_id>-<slug>-plan.md`: files to create or change, approach, what was verified in external documentation (links, versions), ADR check, risks, success criteria. Use plan mode. The dossier is self-contained and public.

### 3. Plan review by the expert committee (ADR-0012)

Skill `committee-review` (`make committee ARGS="..."` then `make meeting ARGS="..."`). The verdict block of the dossier is filled with verdict, session id, meeting number, blockers and the owner's decision. `REJECTED` blocks implementation until the blockers are addressed or the owner writes a waiver. Then the Story moves `New → Specified`, and `Specified → In progress` when implementation starts (skill `story-advance`).

### 4. Implementation

On a dedicated branch (`feat/<cvn_id>-<slug>`, `fix/...`, `refactor/...`). Respect existing patterns. No over-engineering.

### 5. Documentation

Update what the change affects: `CLAUDE.md` if conventions change, the design doc, the runbook if operator steps change, `CHANGELOG.md`, the Grafana dashboard if events change, and a new ADR if a decision with invariants was taken.

### 6. Unit tests

New tests for new code; existing tests updated if behaviour changes. `make qa` MUST pass.

### 7. Pull request

Use the PR template. Title in conventional-commit form with the `cvn_id`. Base branch `main`.

### 8. Code review: CodeRabbit, and the committee for sensitive code

Wait for the automatic CodeRabbit review. Address ALL comments: Major/Minor fixed before merge; Trivial fixed or explicitly justified (skill `cr-round`). PRs touching a sensitive path (`SENSITIVE_RE` in `scripts/guardrails/check.sh`: all of `core/`, `deploy/`, the Dockerfile, the compose file, `.github/` and the guardrails themselves) are also submitted to the committee in `pr_review`; the line `Committee session: <8 hex> (reviewed at <head SHA>)` goes in the PR description before merge, and any later commit needs a new review (`documentation/process/STORY_WORKFLOW.md`). Exempt: documentation, dashboards, configuration only.

### 9. Merge

Squash merge only, by the owner. The branch is deleted after merge. Claude never merges.

### 10. CI

Check that CI passes on `main`. If it fails, fix before deploying.

### 11. Deployment

Follow `documentation/runbooks/deploy-cluster.md` exactly. The image is built from a tagged commit and carries its build SHA. No manual change on the cluster that is not in the runbook.

### 12. System test

Post-deploy smoke from the runbook: the `server_started` event with the deployed build SHA is visible in Grafana (ADR-0013); the public URL refuses unauthenticated requests; Claude lists the tools; each changed tool is called once and its `tool_completed` event is visible.

### 13. Validation and closing the GitHub issue

Close the issue with a validation comment that references the merged PR and the `cvn_id`.

### 14. Closing the Story and the version in OpenProject

Story `In testing → Tested → Closed` after final validation, each transition with verdict and evidence (PR number, commit SHA, session id, smoke result). If it was the last open Story of its version: the owner checks the version's gate, writes the closure note, closes the version and runs the retrospective before opening the next one.

### Flow summary

```text
Pick Story (OpenProject, active version) → Issue → Plan → Committee plan review
→ Implementation → Documentation → Unit tests → PR
→ CodeRabbit + committee PR review → Corrections → Squash merge → CI → Deployment
→ System test (observability evidence) → Close issue → Close Story in OpenProject
→ (if last Story of the version) gate review + close version + retrospective
```

## Critical patterns

### Verify before you code

The MCP specification, the MCP Python SDK and Claude's connector requirements change often. Before writing code against any of them, open the current official documentation (links in the factory and connector design docs), state the version you target, and pin it. Do not author from memory.

### No shortcuts — use the official paths

Never test against a real account with an ad hoc script. Never deploy or hot-fix on the cluster outside the runbook. Never bypass `make` with hand-typed lint or test flags. Shortcuts produce results that cannot be reproduced.

### Secrets

Read from the environment or a secret file, validated at start-up, never logged, never returned in a tool result or an error. Redact the vendor credential headers and bearer tokens in any debug output.

### Nothing private in this repository

OpenProject, the governance checkout, the collector and Grafana are private. Write identifiers only (`cvn_id`, `wp#<n>`, session id, `meeting#<n>`). Never write, paste or quote their addresses, including from tool output or error messages. Never read `.governance.mk`, `.forbidden-strings`, `.env`, or anything in the governance checkout. Run governance targets only inside the user-invoked skills.

### No run without the observability chain

Do not add a flag, default or test shortcut that lets the server start or serve without a working export (ADR-0013). The in-memory exporter is for tests only.

### Open decisions belong to the owner

Auth mode, identity provider, image registry and build location, and the open decisions of each connector design doc: propose, explain the trade-off in a few lines, and wait.
