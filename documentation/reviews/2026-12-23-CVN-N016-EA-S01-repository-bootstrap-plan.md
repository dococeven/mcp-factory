# Plan — CVN-N016-EA-S01 — Repository bootstrap: workspace, toolchain, CI green on an empty project

**Story**: `CVN-N016-EA-S01` · **wp**: `wp#277` · **Issue**: #3 · **Date**: 2026-12-23

## 1. Goal and scope

**Context for the reader.** mcp-factory produces small, self-hosted remote MCP servers ("connectors") that let Claude use the owner's applications through each vendor's official API. One shared `core/` (authentication, configuration, observability, HTTP entry point, upstream discipline), one package and one container per connector; Zotero is the first. TypeScript, strict mode, ES modules. The repository already has a `Makefile` whose targets call npm scripts that do not exist yet, a CI workflow whose Node steps are skipped while there is no `package.json`, a devcontainer with a placeholder image tag, and no `.nvmrc`.

**This Story delivers** a TypeScript workspace on which every routine `make` target works and CI is green:

- `.nvmrc`, `package.json` (no runtime dependency), `package-lock.json`, `tsconfig.json`, `.oxlintrc.json`, `.prettierrc.json`, `.prettierignore`, `vitest.config.ts`;
- one npm script behind each Makefile target;
- the devcontainer image pinned;
- one trivial unit test that proves the runner and coverage work;
- the runtime versions the next Stories will install (MCP SDK, OpenTelemetry), **chosen and recorded here, not installed** (ADR-0006: a dependency enters with the Story that uses it).

**Out of scope**: any code in `core/` or `connectors/` (S03, S05, S06), GitHub settings and CodeRabbit (S02), container image and chart (S04), the local observability compose file (S03).

## 2. Verified facts

Checked on 2026-12-23. "Registry" means `npm view <package>` against the public npm registry.

**Confirmed**

| Fact | Source |
|---|---|
| Node.js 26 "Lithium" is Active LTS since 2026-10-28, maintenance from 2027-10-20, end of life 2029-04-30 | `https://raw.githubusercontent.com/nodejs/Release/main/schedule.json` |
| Latest Node 26 release: **v26.15.1** (2026-12-17) | `https://nodejs.org/dist/index.json` |
| Node runs `.ts` files directly by type stripping (checked locally on v25.6.1, no flag, no warning) | local run; Node documentation "Modules: TypeScript" |
| MCP TypeScript SDK **v2** is "the stable release line implementing the 2026-07-28 spec"; v1 (`@modelcontextprotocol/sdk`) gets bug and security fixes "for at least six months after the v2 release (2026-07-27)" | `https://ts.sdk.modelcontextprotocol.io/v2/`, `https://github.com/modelcontextprotocol/typescript-sdk` README |
| v2 packages: `@modelcontextprotocol/server` (tools, resources, prompts, `createMcpHandler`, `requireBearerAuth`, `oauthMetadataResponse`), `@modelcontextprotocol/node` (Node `IncomingMessage`/`ServerResponse` Streamable HTTP adapter); "install at most one" HTTP adapter | `https://ts.sdk.modelcontextprotocol.io/v2/get-started/packages.html` |
| The server is an OAuth **resource server** only: it verifies tokens, serves RFC 9728 protected resource metadata, answers `401 invalid_token` / `403 insufficient_scope`; `expiresAt` and `expectedResource` must be set | `https://ts.sdk.modelcontextprotocol.io/v2/serving/authorization` |
| The SDK's OpenTelemetry tracing is off by default (`openTelemetry: true` per server); the API "does nothing until an application registers an SDK" | `https://ts.sdk.modelcontextprotocol.io/v2/advanced/opentelemetry.html` |
| `@modelcontextprotocol/server` **2.6.0** (2026-12-17): node `>=20`, depends on `zod ^4.2.0`, `@opentelemetry/api ~1.9.0`, `@modelcontextprotocol/core 2.6.0` | registry |
| `@modelcontextprotocol/node` **2.1.3**: depends on `hono`, `@hono/node-server`; peer `@modelcontextprotocol/server ^2.6.0` | registry |
| `@opentelemetry/sdk-logs` **3.2.0** and `@opentelemetry/exporter-logs-otlp-http` **0.303.0** (2026-12-16): node `>=22.15.0`; peer `@opentelemetry/api >=1.10.0 <1.11.0` (sdk-logs) | registry |
| `typescript` **7.1.2** is the latest release (the native port), binary `tsc` | registry |
| **TypeScript 7 is not supported by `typescript-eslint`**: 8.77.0 and its canary 8.77.1-alpha.6 both have peer `typescript >=4.8.4 <6.1.0`. ESLint is therefore not used | registry |
| `oxlint` **1.99.0** (2026-12-21): node `^20.19 \|\| >=22.12`, native binaries per platform as optional dependencies; peer `oxlint-tsgolint >=7.0.2008` | registry |
| `oxlint-tsgolint` **7.1.2000** (2026-12-17): type-aware backend that "uses the Go implementation of TypeScript 7"; "you do not need to install TypeScript separately"; supports "60 of the 62 type-aware rules from typescript-eslint", with the same options | registry; `https://oxc.rs/docs/guide/usage/linter/type-aware.html` |
| oxlint has `eslint/no-console` and `eslint/no-restricted-imports` (gitignore-style `patterns` groups), and per-file `overrides` with `files` globs; the docs recommend it to "Replace ESLint (recommended for most projects)"; legacy `tsconfig` options such as `baseUrl` are not supported | `https://oxc.rs/docs/guide/usage/linter`, `.../linter/config.html`, `.../linter/rules/eslint/no-restricted-imports` |
| `prettier` **3.10.3** (node `>=14`); oxlint's own formatter `oxfmt` is 0.84.0, not yet 1.0, so Prettier is kept | registry; `https://oxc.rs/docs/guide/usage/formatter.html` |
| `vitest` and `@vitest/coverage-v8` **5.1.2**: node `^22.12 \|\| ^24 \|\| >=26`; peer `@types/node ^22 \|\| >=24` | registry |
| `@types/node` 26.6.12 | registry |
| Devcontainer image `mcr.microsoft.com/devcontainers/typescript-node`: latest tag for Node 26 is **`5.2.7-26-bookworm`** | `https://mcr.microsoft.com/v2/devcontainers/typescript-node/tags/list` |

**Assumed**: type stripping behaves on v26.15.1 as on v25.6.1 (same feature line); checked again in CI, which runs the `.nvmrc` version.

**Could not verify**: whether `@modelcontextprotocol/server` can be installed without `@opentelemetry/api` (not documented). See risk R2.

## 3. Approach

**Files created**

| File | Content |
|---|---|
| `.nvmrc` | `26.15.1` |
| `package.json` | `"private": true`, `"type": "module"`, `"engines": {"node": "26.15.1"}`, `"imports": {"#core/*": "./core/*"}` (Node subpath imports, resolved at runtime and by TypeScript with `nodenext`, so no path-rewriting tool is needed); exact-pinned `devDependencies` (§5); scripts below |
| `package-lock.json` | generated once by `npm install` in this Story, then only `npm ci` |
| `tsconfig.json` | `strict`, `noUncheckedIndexedAccess`, `exactOptionalPropertyTypes`, `module`/`moduleResolution` `nodenext`, `target` `es2024`, `noEmit`, `allowImportingTsExtensions`, `erasableSyntaxOnly` (only syntax Node can strip), `verbatimModuleSyntax`; includes `core`, `connectors`, `templates`, `*.config.ts` |
| `.oxlintrc.json` | categories `correctness` and `suspicious` as errors; `options.typeAware: true`; the type-aware `typescript/*` rules of typescript-eslint's strict-type-checked set listed explicitly (no preset exists; about 40 lines); override on `core/**` and `connectors/**`: `no-console: error` (ADR-0008) and `no-restricted-imports` forbidding `connectors/**` from `core/**` and one connector from another (ADR-0014). Formatting rules are left to Prettier |
| `.prettierrc.json`, `.prettierignore` | defaults, `printWidth: 110`; ignore lockfile, coverage |
| `vitest.config.ts` | environment `node`; coverage provider `v8`, reports `text` and `lcov`, thresholds set to 0 for now (raised by S03) |
| `core/smoke.unit.test.ts` | one assertion, proves the runner, the `.unit.test.ts` suffix and coverage |

**npm scripts behind the Makefile targets**

| Make target | npm script | Command |
|---|---|---|
| `make format` | `format` | `prettier --write .` |
| `make lint` | `lint` | `oxlint --type-aware --deny-warnings && prettier --check .` |
| `make typecheck` | `typecheck` | `tsc --noEmit` |
| `make test-unit` | `test:unit` | `vitest run unit.test contract.test` |
| `make test-integration` | `test:integration` | `vitest run integration.test --passWithNoTests` |
| `make test-cov` | `test:cov` | `vitest run --coverage unit.test contract.test` |
| `make run-local` | `dev:fake` | exits 2 with `event=run_local_refused reason=no_connector_until_S03` (no silent success, ADR-0007) |

**Changed files**: `.devcontainer/devcontainer.json` (image tag `5.2.7-26-bookworm`; the ESLint editor extension replaced by the Oxc one); `CLAUDE.md` (Node environment line gives the version; `make lint` described as oxlint + Prettier check; the commands section loses "created in milestone 1"); `CHANGELOG.md`. CI needs no change: its Node steps already run when `package.json` exists, with `node-version-file: .nvmrc` and the Actions pinned by SHA.

**Why this approach**: no build step and no TypeScript runner dependency (Node strips types itself), Node subpath imports instead of `tsconfig` paths (they work at runtime without a loader), Vitest because it runs TypeScript ES modules without configuration and has a first-party coverage plugin.

## 4. ADR check

| ADR | How it is respected |
|---|---|
| 0002 official APIs only | Only the official MCP SDK is planned; no third-party MCP package |
| 0006 minimal pinned dependencies | Exact versions, lockfile committed, `npm ci` only; no runtime dependency in this Story; every dev dependency justified in §5 and in the PR's `## Dependencies` section; no publish step added |
| 0007 no silent fallback | `dev:fake` fails loudly; `test:integration` passes with no tests only because the tier is empty by design until S05 (stated in the script name and the CHANGELOG) |
| 0008 structured logs | `no-console` enforced by lint on `core/` and `connectors/` from the first commit |
| 0009 public hygiene | No host, account or key in any file; pre-commit forbidden-strings hook runs |
| 0013 observability chain | Not touched: no server code. The runtime OpenTelemetry versions are chosen here (§5) for S03 |
| 0014 factory | `core/` ↔ `connectors/` import rules enforced by lint |
| Others (0004, 0005, 0010–0012, 0015, 0017) | Not affected |

No new ADR needed.

## 5. Dependencies

**Installed in this Story (dev only, exact versions)**

| Package | Version | Why |
|---|---|---|
| `typescript` | 7.1.2 | type-check (`tsc --noEmit`) |
| `@types/node` | 26.6.12 | Node 26 types |
| `oxlint` | 1.99.0 | lint |
| `oxlint-tsgolint` | 7.1.2000 | type-aware lint rules, on TypeScript 7 |
| `prettier` | 3.10.3 | formatting |
| `vitest` | 5.1.2 | test runner |
| `@vitest/coverage-v8` | 5.1.2 | coverage for `make test-cov` |

Seven direct dev dependencies; transitive ones are fixed by the lockfile. `npm audit --audit-level=high` must pass.

**Chosen for later Stories, not installed here**

| Package | Version | Story |
|---|---|---|
| `@modelcontextprotocol/server` | 2.6.0 | S03 |
| `@modelcontextprotocol/node` | 2.1.3 | S03 |
| `zod` | 4.6.7 (required by the SDK; tool schemas) | S03 |
| `@opentelemetry/api` | 1.10.0 | S03 |
| `@opentelemetry/sdk-logs` | 3.2.0 | S03 |
| `@opentelemetry/exporter-logs-otlp-http` | 0.303.0 | S03 |
| `@opentelemetry/resources` | 3.2.0 | S03 |
| `@opentelemetry/semantic-conventions` | 1.45.0 | S03 |

Versions are re-checked at the start of S03; any change is recorded in its dossier.

## 6. Risks and rollback

- **R1 — oxlint instead of ESLint.** Chosen by the owner so that the whole toolchain is on TypeScript 7. Two of the 62 type-aware typescript-eslint rules are missing, and the strict set is listed by hand rather than taken from a preset. oxlint and its type-aware backend ship native binaries per platform (as TypeScript 7 does); they install as optional dependencies with `npm ci --ignore-scripts`. If a rule proves missing or wrong, the fallback is TypeScript 6.0.3 with ESLint, a separate chore.
- **R2 — Two copies of `@opentelemetry/api` in S03.** The MCP SDK asks for `~1.9.0`, the logs SDK for `1.10.x`; npm will nest a 1.9.x copy under the MCP SDK. The OpenTelemetry API keeps one global registry and accepts a registered API of the same major and a higher minor, and the SDK's own tracing stays off (`openTelemetry` unset), so no functional effect is expected. S03 must verify it with `npm ls @opentelemetry/api` and a test that the exported events still arrive.
- **R3 — v1 vs v2 of the MCP SDK.** v2 is the stable line and implements the newer spec; v1 support ends no earlier than about 2027-01-27. Choosing v2 avoids a migration within weeks.
- **R4 — Node type stripping** forbids non-erasable syntax (enums, namespaces, parameter properties). `erasableSyntaxOnly` makes `tsc` reject them, so the failure is at type-check time, not at run time.
- **Rollback**: revert the squash commit; the repository returns to its current state (CI skips Node steps without `package.json`).

## 7. Test plan

- Locally under Node 26.15.1: `make install`, `make qa` (format, lint, typecheck, unit tests), `make test-cov`, `make test-integration`, `make security`; `make run-local` exits 2 with the refusal event.
- Lint negative checks, run once and recorded in the PR: a `console.log` in a file under `core/` fails `make lint`; an import from `connectors/` in `core/` fails `make lint`. A floating promise in a sample file fails `make lint` (proves the type-aware backend runs). The sample files are deleted before commit.
- CI: the `qa` job runs all Node steps (no longer skipped) and is green on the PR.

## 8. Success criteria

1. `.nvmrc` = `26.15.1`; devcontainer image `typescript-node:5.2.7-26-bookworm`.
2. `package.json` has no version range and no runtime dependency; lockfile committed; `npm ci --ignore-scripts` succeeds.
3. Every Makefile target in §3 runs its npm script; `make qa` green locally and in CI.
4. The two lint negative checks fail as expected, and one type-aware rule (`typescript/no-floating-promises`) is shown to fire on a sample.
5. Runtime versions for S03 recorded (§5).
6. `CLAUDE.md` and `CHANGELOG.md` updated.

## 9. Questions for the owner

1. ~~TypeScript 6.0.3 with ESLint, or 7.1.2 with another linter (R1)?~~ **Decided by the owner on 2026-12-23: TypeScript 7.1.2 with oxlint and Prettier.**
2. ~~Accept MCP SDK v2 rather than v1 (R3)?~~ **Decided by the owner on 2026-12-23: v2.** v1 is not used.
3. Coverage threshold 0 in this Story, raised in S03 — or a minimum now?

---

## Verdict

**Verdict**: `PASSED | REJECTED` · **Date**: YYYY-MM-DD · **Committee session**: `<8 hex>` · **Meeting**: `meeting#<n>`

**Blockers**:

**Owner decision**: <accepted / waiver with reasons>
