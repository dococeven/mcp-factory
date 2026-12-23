# Plan — CVN-N016-EA-S01 — Repository bootstrap: workspace, toolchain, CI green on an empty project

**Story**: `CVN-N016-EA-S01` · **wp**: `wp#277` · **Issue**: #3 · **Date**: 2026-12-23 · **Revision**: 2

**Previous review**: revision 1 (commit `bc01ca6`, digest `8dfb96e0…4b2d`), manual session `b9e71674`, `REJECTED`, no meeting. Blocker B1 (isolation between connectors not proven) → §3 lint rules and §5 checks 1–4. Recommendations: M1 (prove native TypeScript execution) → §5 check 5; M2 (no hand-copied ESLint preset) → §3; M3 (bound the empty-tier tolerances) → §6. The dossier was also cut to what this Story decides.

## 1. Goal and scope

mcp-factory produces small, self-hosted remote MCP servers ("connectors"): one shared `core/`, one package per connector under `connectors/<name>/`, TypeScript strict, ES modules. The `Makefile` targets exist but call npm scripts that do not; CI skips its Node steps while there is no `package.json`; the devcontainer image tag is a placeholder.

**Delivers**: a workspace on which every routine `make` target works and CI is green, with no runtime dependency. **Out of scope**: any code in `core/` or `connectors/`, GitHub settings (S02), the runtime dependencies (S03), container and chart (S04).

## 2. Decisions and verified facts

Checked on 2026-12-23 against the npm registry and the official pages cited.

| Decision | Basis |
|---|---|
| Node **26.15.1**, pinned in `.nvmrc` and `engines` | Node 26 is Active LTS; latest release (`nodejs.org/dist/index.json`) |
| TypeScript **7.1.2** (owner's decision) | Latest release. `typescript-eslint` does not accept TypeScript 7 (peer `<6.1.0`), so ESLint is not used |
| Lint: **oxlint 1.99.0** with **oxlint-tsgolint 7.1.2000** | Type-aware backend built on TypeScript 7; has `no-console`, `no-restricted-imports` with gitignore-style `patterns`, and per-file `overrides` (`oxc.rs/docs/guide/usage/linter`) |
| Format: **Prettier 3.10.3** | Stable; oxlint's own formatter is still 0.x |
| Tests: **Vitest 5.1.2** + `@vitest/coverage-v8` 5.1.2 | Node `>=26` supported |
| No build step, no TypeScript runner | Node runs `.ts` by type stripping and ignores `tsconfig.json` at run time (`nodejs.org/api/typescript.html`); `erasableSyntaxOnly` makes `tsc` reject what Node cannot strip |
| Devcontainer `typescript-node:5.2.7-26-bookworm` | Latest Node 26 tag (`github.com/devcontainers/images`, `src/typescript-node`) |
| MCP SDK **v2** (owner's decision) | Stable line. Installed in S03, not here |
| Coverage threshold **0** in S01 | No application code yet; the Story proves that coverage is collected and reported |

## 3. Approach

| File | Content |
|---|---|
| `.nvmrc` | `26.15.1` |
| `package.json` | `private`, `"type": "module"`, `engines.node` `26.15.1`, `"imports": {"#core/*": "./core/*"}` (Node subpath imports, resolved at run time and by `tsc` with `nodenext`); exact-pinned dev dependencies (§4); scripts below |
| `package-lock.json` | generated once here, then `npm ci` only |
| `tsconfig.json` | `strict`, `noUncheckedIndexedAccess`, `exactOptionalPropertyTypes`, `nodenext`, `noEmit`, `allowImportingTsExtensions`, `erasableSyntaxOnly`, `verbatimModuleSyntax` |
| `.oxlintrc.json` | categories `correctness` and `suspicious` as errors; `typeAware: true`; type-aware rules kept only where they give a named guarantee: `no-floating-promises`, `no-misused-promises`, `await-thenable`, `no-unsafe-argument`, `no-unsafe-assignment`, `no-unsafe-return`; the ADR rules below |
| `.prettierrc.json`, `.prettierignore` | `printWidth: 110`; ignore lockfile and coverage |
| `vitest.config.ts` | environment `node`; coverage `v8`, reports `text` and `lcov` |
| `core/smoke.unit.test.ts` | one assertion |

**ADR rules in `.oxlintrc.json`** (ADR-0008, ADR-0014):

- override `core/**`, `connectors/**`: `no-console: error`;
- override `core/**`: `no-restricted-imports` with pattern groups matching any specifier that reaches `connectors/` (`**/connectors/**`);
- one override per connector, `connectors/<name>/**`: `no-restricted-imports` with pattern groups refusing any relative specifier that climbs out of the connector (`../../**` from `src/`, `../**` from the package root) and any specifier naming `connectors/`. A connector reaches `core` only through `#core/*`, which no pattern blocks. The per-connector override is added from `templates/connector/` when a connector is created.

If check 2 below cannot be made to fail with these patterns, the connector-to-connector guarantee is **not** claimed in S01: the dossier of S06 (first connector) carries it, and the PR states it.

**npm scripts**

| Make target | Script | Command |
|---|---|---|
| `make format` | `format` | `prettier --write .` |
| `make lint` | `lint` | `oxlint --type-aware --deny-warnings && prettier --check .` |
| `make typecheck` | `typecheck` | `tsc --noEmit` |
| `make test-unit` | `test:unit` | `vitest run unit.test contract.test` |
| `make test-integration` | `test:integration` | `vitest run integration.test --passWithNoTests` |
| `make test-cov` | `test:cov` | `vitest run --coverage unit.test contract.test` |
| `make run-local` | `dev:fake` | exits 2, `event=run_local_refused reason=no_connector_until_S03` (ADR-0007) |

**Also changed**: devcontainer image tag and editor extension (Oxc instead of ESLint); `CLAUDE.md` (Node version, `make lint` = oxlint + Prettier); `CHANGELOG.md`. CI unchanged: its Node steps start running once `package.json` exists.

## 4. Dependencies (dev only, exact versions)

`typescript` 7.1.2 · `@types/node` 26.6.12 · `oxlint` 1.99.0 · `oxlint-tsgolint` 7.1.2000 · `prettier` 3.10.3 · `vitest` 5.1.2 · `@vitest/coverage-v8` 5.1.2.

Seven direct dependencies; `npm audit --audit-level=high` must pass. oxlint, its backend and TypeScript 7 ship native binaries as optional per-platform packages; they install with `npm ci --ignore-scripts`. No runtime dependency: S03 introduces MCP SDK v2 and OpenTelemetry, and verifies exact versions, peer dependencies and telemetry interoperability before installing them.

## 5. Test plan

Locally under Node 26.15.1: `make install`, `make qa`, `make test-cov`, `make test-integration`, `make security`; `make run-local` exits 2.

One-off checks with temporary files, results recorded in the PR, files deleted before commit. Two synthetic connectors `connectors/tmp-a/` and `connectors/tmp-b/`:

| # | Case | Expected |
|---|---|---|
| 1 | `core/` imports `connectors/tmp-a/` | `make lint` fails |
| 2 | `tmp-a` imports `tmp-b` (relative path) | `make lint` fails |
| 3 | `tmp-a` imports its own module | passes |
| 4 | `tmp-a` imports `#core/...` | passes |
| 5 | `node core/tmp-smoke.ts`: a type annotation and a `#core/...` import, run by Node itself | prints its value, exit 0 |
| 6 | `console.log` in `core/` | `make lint` fails |
| 7 | floating promise in `core/` | `make lint` fails (type-aware backend runs) |

CI: the `qa` job runs every Node step and is green on the PR.

## 6. Risks and obligations

- **oxlint instead of ESLint**: 2 of typescript-eslint's 62 type-aware rules are missing; none of the six kept above. Fallback if a needed rule proves missing: TypeScript 6.0.3 with ESLint, as a separate chore.
- **Carried obligations**: S03 raises the coverage threshold with the first `core/` code; S05 removes `--passWithNoTests` from `test:integration` with the first integration test; S06 carries the connector-isolation guarantee if check 2 cannot be made to fail here.
- **Rollback**: revert the squash commit.

## 7. Success criteria

1. `.nvmrc` = `26.15.1`; devcontainer tag `5.2.7-26-bookworm`.
2. `package.json` has no version range and no runtime dependency; lockfile committed; `npm ci --ignore-scripts` succeeds.
3. Every target in §3 runs its script; `make qa` green locally and in CI.
4. Checks 1, 3–7 behave as expected; check 2 fails as expected, or the deferral to S06 is written in the PR.
5. `CLAUDE.md` and `CHANGELOG.md` updated; obligations of §6 recorded on the S03, S05 and S06 issues.

**Owner decisions (2026-12-23)**: MCP SDK v2; TypeScript 7.1.2 with oxlint and Prettier; coverage 0 in S01.

---

## Verdict

**Verdict**: `PASSED` · **Date**: 2026-12-23 · **Committee session**: `66f4efb3` (manual) · **Meeting**: none · **Dossier digest**: `7d99bb49e8602f6b3fe81762eeb601d069f781b90df2757b2d52fcdc9096725b`

**Blockers**: none. Session `b9e71674` (revision 1, `REJECTED`): B1, M1, M2, M3 closed. Note for S06: check that `#core/*` resolves from a connector's own `package.json` (subpath imports are scoped to their package).

**Post-review edit (CodeRabbit, PR #20)**: in §2, the registry API endpoint cited for the devcontainer tag was replaced by the image's public documentation; no decision changed. The digest above is that of the reviewed text.

**Owner decision**: Previous decisions endorsed.

**Waiver**: Owner waiver, 2026-12-23: the plan review was manual (sessions `b9e71674`, `66f4efb3`), so no OpenProject meeting exists; the meeting criterion of `Specified` is waived for this Story. Given by the owner and written on the owner's instruction.
