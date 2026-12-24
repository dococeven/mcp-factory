# Plan — CVN-N016-EA-S01 — Repository bootstrap in Python

**Story**: `CVN-N016-EA-S01` · **wp**: `wp#277` · **Issue**: #3 · **Date**: 2026-12-24 · **Revision**: 1

**Why this Story is reopened**: ADR-0000 (PR #27) states the owner's founding rule: all code is written in Python. The first delivery of this Story set up a TypeScript toolchain. This plan replaces the plan of 2026-12-23, which is kept as history.

## 1. Goal and scope

mcp-factory produces small, self-hosted remote MCP servers ("connectors"): one shared package `core/`, one package per connector under `connectors/<name>/`.

**Delivers**: the TypeScript toolchain is removed and a Python one replaces it. Every routine `make` target works, CI is green, and the rules that the linter enforced before are enforced again.

**Out of scope**: application code and runtime dependencies (S03), container image and chart (S04).

## 2. Decisions for the owner

| # | Subject | Proposal | Why | Rejected |
|---|---|---|---|---|
| D1 | Python version | **3.14.11** | Bug fixes until October 2027, security fixes until October 2030 | 3.15.3: also works, but the series is under three months old. 3.13: security fixes only since October 2026 |
| D2 | Packages and environment | **uv 0.14.0** | One tool installs Python itself, the packages and the lockfile with hashes; refuses a stale lockfile | pip with pip-tools: several tools, and Python installed separately. Poetry: does not install Python |
| D3 | Lint and format | **Ruff 0.17.8** | One tool for both | Black, isort and Flake8: three tools |
| D4 | Types | **mypy 2.5.0**, strict | Written in Python | pyright and basedpyright: they install Node.js. ty: young |
| D5 | Tests | **pytest 9.2.0** with **pytest-cov 7.1.0** | Usual choice; strict mode | unittest: kept for `scripts/` only |
| D6 | Isolation between packages | **import-linter 2.18** | Checks the whole import graph, relative and nested imports included | Ruff alone: cannot express "no connector imports another" |

## 3. Verified facts

Checked on 2026-12-24: versions on PyPI, Python support dates on endoflife.date. Behaviour was measured in a throwaway project on macOS (arm64) with the versions above.

| # | Measured | Result |
|---|---|---|
| F1 | `uv sync --locked` without a lockfile, and with a `pyproject.toml` that no longer matches it | refused both times |
| F2 | Installation with `no-build = true` (no package may run build code at installation) | succeeds, 20 packages |
| F3 | Packages expected in S03 (`mcp` 2.4.1, `opentelemetry-sdk` and `opentelemetry-exporter-otlp-proto-http` 1.46.2) | install together, without build, and import on 3.14.11 and 3.15.3 |
| F4 | `uv audit` | no known vulnerability, for the tools and for the S03 packages; uv marks the command experimental |
| F5 | import-linter and an import made through `importlib` | **not detected**; closed by a Ruff ban on `importlib` |
| F6 | import-linter and a connector folder without `__init__.py` | **not detected**; closed by Ruff rule `INP001` |
| F7 | `pytest` when no test is selected | exit code 5, a failure |
| F8 | Ruff `S110` on `except ValueError: pass` | **not detected** by default (found during implementation); closed by `check-typed-exception` |

**Not verified yet**: the toolchain on Linux (the CI run of the PR proves it), the devcontainer.

## 4. Approach

**Removed**: `package.json`, `package-lock.json`, `.nvmrc`, `tsconfig.json`, `vitest.config.ts`, `.oxlintrc.json`, `.prettierrc.json`, `.prettierignore`, `core/smoke.unit.test.ts`.

**Added**

| File | Content |
|---|---|
| `.python-version` | `3.14.11`, the single pin (ADR-0000, invariant 3) |
| `pyproject.toml` | no runtime dependency; exact-pinned `dev` group; `[tool.uv]` `package = false`, `no-build = true`, `required-version`; configuration of every tool |
| `uv.lock` | generated here, then `--locked` everywhere |
| `core/__init__.py`, `connectors/__init__.py`, `core/test_smoke.py` | empty packages and one test |

**Rules**

- Ruff: errors, imports, `B`, `S` (security), `ASYNC`, `ANN`, `BLE` and `S110` (no swallowed exception, ADR-0007), `T20` (no `print`, ADR-0008), `INP`, and the ban on `importlib`. The connector registry (S03) needs no `importlib`: a plain import inside a function is enough.
- mypy: `strict`, plus an error on a coroutine that is never awaited.
- import-linter: `core` never imports `connectors`; the connectors are independent of each other. Only the registry may import connectors, and only the entry point may import the registry.
- pytest: strict mode. The slow tier carries the marker `integration`. **A test without a marker runs in the fast tier**, so that a forgotten marker cannot hide a test.

**Make targets** (names unchanged)

| Target | Command |
|---|---|
| `install` | `uv sync --locked` |
| `format` | `ruff check --fix`, then `ruff format` |
| `lint` | `ruff check`, `ruff format --check`, `lint-imports` |
| `typecheck` | `mypy .` |
| `test-unit` | `pytest -m "not integration"` |
| `test-integration` | `pytest -m integration`; exit code 5 accepted until S05 only |
| `test-cov` | the fast tier with coverage; threshold 0 until S03 |
| `security` | `uv audit --locked`, then detect-secrets |
| `run-local` | refuses with exit code 2 until S03 (unchanged) |

**Adapted**

- `ci.yml`: `qa` uses `astral-sh/setup-uv` v10.4.2 (pinned by SHA) in place of `setup-node`, then the make targets; its steps are no longer conditional. `repo-hygiene` refuses a version range in `pyproject.toml` and any file forbidden by ADR-0000 (invariants 1 and 2).
- `scripts/guardrails/check.sh`: G4 watches `pyproject.toml`, `uv.lock` and the Dockerfile; its tests follow.
- `.pre-commit-config.yaml`, `.gitignore`, `.coderabbit.yaml`, devcontainer (`devcontainers/python:3.3.4-3.14-trixie`), editor extensions, PR template.
- `CLAUDE.md`, `factory.md`, Zotero design, `CLAUDE_CODE_SESSIONS.md`, `CHANGELOG.md`.
- ADR-0002, 0006 and 0008: only the words that name npm, `fetch` or `console.log`; the rules do not change.

**Layout**: a connector becomes `connectors/<name>/client/` and `connectors/<name>/tools/`. The `src/` level disappears, because it would become part of every Python import path.

**Left as is**: the Python scripts in `scripts/` stay on the standard library and outside Ruff and mypy. They run with the owner's system Python, which is older than 3.14, and Ruff would rewrite them with syntax it cannot read.

## 5. ADR check

| ADR | How it is respected |
|---|---|
| 0000 | invariants 1 to 4 become true and are checked by CI |
| 0006 | exact versions, committed lockfile with hashes, `--locked`, `no-build`; no publishing. The new action is pinned by SHA |
| 0007, 0008 | swallowed exceptions and `print` refused by lint |
| 0010, 0012 | the PR touches `.github/` and the guardrails: a PR review at its exact head is required |
| 0014 | isolation proven by the checks of section 7 |

No new ADR.

## 6. Dependencies

Development only: `ruff` 0.17.8, `mypy` 2.5.0, `pytest` 9.2.0, `pytest-cov` 7.1.0, `import-linter` 2.18. That is 20 packages in all, against no runtime dependency. Seven npm development dependencies are removed.

## 7. Test plan

Locally and in CI: `make install`, `lint`, `typecheck`, `test-cov`, `test-integration`, `security`, `script-tests`; `run-local` exits 2.

One-off checks with two synthetic connectors, deleted before the commit, results recorded in the PR. All were already observed once in the throwaway project; they are repeated on the real configuration.

| # | Case | Expected |
|---|---|---|
| 1 | `core` imports a connector | lint fails |
| 2 | a connector imports another: absolute, relative, or inside a function | lint fails, three times |
| 3 | a connector imports the registry | lint fails |
| 4 | a connector imports its own modules and `core` | passes |
| 5 | `importlib` in `core`; connector folder without `__init__.py` | lint fails, twice |
| 6 | `print`; swallowed exception | lint fails, twice |
| 7 | coroutine never awaited; function without types | typecheck fails, twice |
| 8 | unknown marker; `async` test with no plugin | pytest fails, twice |
| 9 | version range in `pyproject.toml`; stale lockfile; a `.ts` file | the matching CI check fails, three times |

## 8. Risks and rollback

- **`uv audit` is experimental**: the uv version is pinned, so the command changes only when we upgrade. Fallback: `pip-audit`.
- **uv downloads Python** from its publisher's builds, not from python.org: accepted for development and CI. S04 decides the container's Python.
- **Carried obligations**: S03 raises the coverage threshold and chooses the plugin for `async` tests; S05 removes the tolerance of exit code 5.
- **Rollback**: revert the squash commit.

## 9. Success criteria

1. No file forbidden by ADR-0000 remains, and CI refuses a new one.
2. Python and all packages are pinned; `make install` succeeds from the lockfile alone.
3. `make qa` green locally, CI green on the PR.
4. Checks 1 to 9 behave as expected.
5. No document describes npm or TypeScript as current; reviews, Story history and past changelog entries are kept.

## 10. Questions for the owner

Do you approve D1 to D6 and the removal of the `src/` level?

---

## Verdict

**Verdict**: `PASSED` · **Date**: 2026-12-24 · **Committee session**: `e78f7c2e` · **Meeting**: `meeting#281`

**Blockers**: none.

**Owner decision**:

**Waiver**:
