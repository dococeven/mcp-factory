# Plan — `<story id: to be created>` — Local documentation site with architecture diagrams

**Story**: `<to be created by the owner>` · **wp**: `wp#<n>` · **Issue**: #<n> · **Date**: 2026-12-13 · **Revision**: 2 (owner review of revision 1 integrated)

> Draft written before the Story exists. The owner creates the Story (`make op-create-story`) and renames this file to `2026-12-13-<cvn_id>-docs-site-diagrams-plan.md` before the committee review.

## 1. Goal and scope

**Goal.** Give the repository a reproducible way to read `documentation/` as a browsable static site on the developer's machine, and a single, versioned C4 model as the source of the architecture diagrams, rendered inside that site.

**In scope (first delivery)**

- A static site generator configured over the existing `documentation/` folder, with no move of existing files.
- A diagram toolchain: one C4 model (`workspace.dsl`) in the repository, exported by `make diagrams`, rendered into the site.
- Exactly two views: the factory **system context** and the factory **containers** (the architecture already described in `CLAUDE.md` and `documentation/design/factory.md`).
- Exact-pinned docs tooling installed in an isolated environment.
- `make` targets: `docs-install`, `docs-build` (strict), `docs-serve`, `diagrams`, `diagrams-check`.
- Dev container: the docs tooling is installed by `postCreateCommand`.
- Two CI jobs, both blocking: `docs` (strict build, no Docker) and `diagrams-check` (re-export and diff, Docker).
- A site that renders fully with external network requests blocked.

**Out of scope**

- The connector anatomy view (component level). Deferred to a follow-up Story once the first connector's structure exists in code; listing it here without a success criterion was an inconsistency in revision 1.
- Publishing the site anywhere (GitHub Pages, NAS, any host). ADR-0006 forbids publishing workflows; the site is built and served locally only.
- Any change to `core/`, `connectors/`, the connector Dockerfile or the runtime image.
- Diagrams of a specific deployment (real hostnames, tunnel, NAS): forbidden by ADR-0009.
- Rewriting existing documentation content, beyond fixing links the strict build reports.

## 2. Verified facts

Checked on 2026-12-13.

**Confirmed**

| Fact | Source |
|---|---|
| Latest `mkdocs` on PyPI is 1.6.1; latest `mkdocs-material` is 9.8.2 and requires `mkdocs>=1.6,<2`. | PyPI JSON API |
| Material for MkDocs is in maintenance mode: critical bugs and security fixes until 2027-05-05. | https://squidfunk.github.io/mkdocs-material/blog/2025/11/05/zensical/ |
| The Material team describes MkDocs 1.x as unmaintained. MkDocs 2.0 (pre-release) drops plugins, uses TOML with no migration path, and is incompatible with Material. | https://squidfunk.github.io/mkdocs-material/blog/2026/02/18/mkdocs-2.0 |
| Zensical: successor by the Material team, MIT, reads `mkdocs.yml`, subset of MkDocs plugins. Latest 0.1.6 (2026-12-08). Does not depend on `mkdocs`. | Same post; PyPI JSON API |
| Zensical validates internal links (`invalid_links`) and anchors (`invalid_link_anchors`) by default, as warnings; `strict: true` in `mkdocs.yml` (or `--strict`) makes the build exit 1 after reporting all issues. | https://zensical.org/docs/setup/validation/ |
| Zensical loads Google Fonts unless `theme.font: false`, which falls back to system fonts. | https://zensical.org/docs/setup/fonts/ |
| Zensical renders Mermaid in the browser via a `pymdownx.superfences` custom fence. | https://zensical.org/docs/authoring/diagrams/ |
| `mkdocs-kroki-plugin` 1.8.0 requires `mkdocs<=1.6.1` plus `properdocs`, `httpx`, `defusedxml`, `result`; default server is the public `https://kroki.io`. | PyPI JSON API and README |
| Structurizr CLI and Lite are end of life, replaced by commands of one tool (`local`, `export`, `validate`, ...). | https://docs.structurizr.com/eol |
| `export` formats include `mermaid`, `plantuml/c4plantuml`, `static`, `json`, `png`, `svg`. | https://docs.structurizr.com/export |
| Official images: `structurizr/structurizr:2026.09.19` (hardened Alpine), `2026.09.19-noble` (for CI), `2026.09.19-playwright` (Playwright base, "includes the dependencies needed for PNG/SVG export"), `preview`. Java 21 for the `.war`. All commands are free except `server`. | https://docs.structurizr.com/binaries |
| **Contradiction:** the PNG/SVG export page says export is not available in the prebuilt Docker image and only works from source or the preview `.war`. It drives headless Chromium through Playwright, and the first run downloads Chromium. | https://docs.structurizr.com/export/png-and-svg |
| VitePress: latest stable `1.6.4` (2025-08-05, depends on Vite 5); `next` is `2.0.0-alpha.21` (2026-10-25). MIT. Dependency tree includes Vue, Vite, Shiki, minisearch, `@docsearch/*`. | npm registry |
| VitePress `srcDir` reads Markdown from a folder in place; `srcExclude` excludes globs; dead links fail the build by default (`ignoreDeadLinks: false`). | https://vitepress.dev/reference/site-config |
| VitePress local search (`provider: 'local'`) builds an in-browser minisearch index, no server. | https://vitepress.dev/reference/default-theme-search |

**Assumed (to settle in the trials of §3.4)**

- Where Zensical loads the Mermaid JavaScript from (bundled or a CDN).
- Whether a Mermaid block can be included from a `.mmd` file (snippets) rather than pasted into the page.
- Whether VitePress's dead-link check also covers anchors (the page only describes links).
- `python3` and `venv` are available in the dev container base image (the current `postCreateCommand` already uses `pipx`).
- Kroki latest release `v0.34.0` (25 October, year read as 2026). Only relevant to the rejected Kroki option.

**Could not verify**

- Zensical support for `mkdocs-kroki-plugin` (assumed unsupported).
- What `properdocs` is exactly (it may be a fork of MkDocs).

## 3. Approach

### 3.1 Candidates

Four combinations are compared. Kroki at build time (any generator) and MkDocs 1.6.1 + Material are kept in §3.3 as rejected alternatives.

| | **A — Zensical + Structurizr → Mermaid** | **B — Zensical + Structurizr → SVG** | **C — VitePress + Structurizr → SVG** | **D — Zensical + Mermaid written in pages** |
|---|---|---|---|---|
| What it brings | One C4 model; strict link and anchor validation; documented Mermaid support; browser preview | Same site and model; diagrams readable without a Mermaid engine in the browser; rendering independent of the generator | Reuses the repository's Node tooling; `srcDir` reads `documentation/` in place; local search; SVG as plain Markdown images | Shortest chain for two diagrams |
| Diagram source | `workspace.dsl` | `workspace.dsl` | `workspace.dsl` | Each page |
| Shared C4 model | Yes | Yes | Yes | No: shared elements maintained by hand in each view |
| Export step | `structurizr/structurizr` (plain image) `export -format mermaid` | Playwright image or `.war` + headless Chromium | Same as B | None |
| Browser-side JS for diagrams | Mermaid (origin to verify) | None | None | Mermaid |
| New toolchain | Python venv (Zensical tree) | Python venv | npm devDependencies (Vue, Vite, Shiki...) | Python venv |
| Maturity risk | Zensical 0.x | Zensical 0.x; SVG export in Docker contradicted by the docs | VitePress stable is 16 months old on Vite 5; 2.0 still alpha. `package.json` does not exist yet (bootstrap Story). | Zensical 0.x |
| To verify | `.mmd` inclusion, both views legible, offline load | SVG export reproducible in Docker | Existing links and anchors, SVG export | Accept dropping the shared-model requirement |

### 3.2 Recommendation (conditional)

**A — Zensical + Structurizr → Mermaid**, provided that trials T1–T3 pass: both views are legible, the site renders with external requests blocked, and regeneration is checked in CI.

- If Mermaid legibility fails (T2) → **B**, keeping the site and the model, if T4 shows the SVG export is reproducible in a pinned container.
- If the owner sets "Node tooling only" as a repository goal → **C**, after the bootstrap Story has created `package.json`, and accepting VitePress 1.6.4 or the 2.0 alpha.
- **D** only if the owner drops the shared C4 model requirement.

The generator and diagram choice is an owner decision (§9).

### 3.3 Rejected alternatives

- **MkDocs 1.6.1 + Material 9.8.2.** Mature, but its maintainers end support on 2027-05-05 and MkDocs 2.0 breaks it. Kept only as an emergency fallback for A, B or D.
- **Kroki at build time (`mkdocs-kroki-plugin` + self-hosted `yuzutech/kroki`).** Pins MkDocs 1.x, adds four transitive packages and a running server to every build, and by default sends diagram content to the public `kroki.io` (contrary to ADR-0007 and ADR-0009 unless guarded).

### 3.4 Trials before the committee review

Short, throw-away spikes on a scratch branch, no dependency committed. Each produces a written result (pass/fail, versions, one screenshot) appended to this dossier as §10.

| # | Trial | Pass condition |
|---|---|---|
| T1 | Zensical 0.1.6 over `documentation/` with `strict: true` | Build result and list of reported broken links/anchors in the existing Markdown |
| T2 | Two-view `workspace.dsl` → `export -format mermaid` → included from `.mmd` into a Zensical page | Both views legible; inclusion works without copy-paste |
| T3 | Serve the T2 site with all external requests blocked (headless browser with a request filter that aborts any non-local URL), `theme.font: false` | Zero external requests; diagrams, fonts and scripts load |
| T4 | `structurizr/structurizr:2026.09.19-playwright` → `export -format svg -workspace ...` | SVG produced without network access after image pull, identical on two runs |
| T5 (only if C is still in play) | VitePress `srcDir: documentation` | Build result; count of broken links and anchors; SVG embedding |

### 3.5 Files (option A)

| File | Change |
|---|---|
| `mkdocs.yml` (new) | `site_name`, `docs_dir: documentation`, navigation, `strict: true`, `validation` with `invalid_links` and `invalid_link_anchors` on, `theme.font: false`, `pymdownx.superfences` Mermaid fence, snippets for `.mmd` inclusion (if T2 confirms), `exclude_docs` per §9. No `site_url` (nothing is published). |
| `documentation/requirements-docs.txt` (new) | Exact versions **with hashes** for the generator and its full tree (generated once with `pip-compile --generate-hashes` in a throw-away environment; the tool itself is not added to the repository). |
| `documentation/architecture/workspace.dsl` (new) | C4 model: user, Claude, tunnel, `mcp-<connector>`, vendor API, collector, Loki, Grafana. Reserved names only (`example.invalid`). Two views: context, containers. |
| `documentation/architecture/generated/*.mmd` (new, generated) | Output of `make diagrams`. Header comment: generated, do not edit. |
| `documentation/architecture/index.md` (new) | Pages including the generated views. |
| `documentation/assets/` (if T3 shows a CDN) | Vendored Mermaid script, pinned and hash-checked. |
| `Makefile` | `docs-install` (creates `.venv-docs`, `pip install --require-hashes`), `docs-build`, `docs-serve` (binds `127.0.0.1` only), `diagrams` (pinned Structurizr image by digest, repository mounted read-only except the output folder, `--network none` after pull), `diagrams-check` (re-export to a temporary folder and diff; exit 1 on drift or on a missing generated file). |
| `.gitignore` | `.venv-docs/`, `site/`. |
| `.devcontainer/devcontainer.json` | `postCreateCommand` adds `make docs-install`. |
| `.github/workflows/ci.yml` | Job `docs`: `actions/setup-python` pinned by SHA, `make docs-install`, `make docs-build`. Separate job `diagrams-check`: `make diagrams-check` (Docker available on `ubuntu-latest`). Both required, so a `workspace.dsl` changed without regeneration blocks the PR while the site build stays independent of Docker. |
| `CLAUDE.md` | Common commands: the five new targets. |
| `README.md` | One line: how to read the docs locally. |
| `CHANGELOG.md` | Entry. |
| `documentation/adr/0015-documentation-toolchain.md` (new) + `index.md` | See §4. |

For B, the `.mmd` files become `.svg` and the Mermaid fence and assets disappear. For C, `mkdocs.yml` and the Python venv are replaced by `.vitepress/config.ts` and npm devDependencies.

### 3.6 Migration cost if the generator must change later

Revision 1 called a fallback to MkDocs + Material "a one-line change". That was understated. A change of generator means: replacing the pinned dependency tree and its hashes, revalidating the Make targets and CI job, checking that each Markdown extension (superfences, snippets, admonitions) behaves the same, and re-running the strict build and the offline test. Keeping the Markdown close to CommonMark and the diagrams in a generator-neutral format (`workspace.dsl`, and SVG in B) is what keeps that cost low, not the shared `mkdocs.yml`.

## 4. ADR check

- **ADR-0006 (minimal pinned dependencies).** Invariant 5 limits *runtime* dependencies; the docs toolchain is development-only and never enters the connector image, but the spirit applies. Respected by: exact versions and hashes (`--require-hashes`, or the npm lockfile for C), isolated venv, Structurizr image pinned by digest, the new CI action pinned by SHA, no publish step. A **new ADR-0015** records the docs toolchain choice, the "no publication" rule and the "no external rendering service, site renders offline" rule.
- **ADR-0007 (no silent fallback).** Strict build: a broken link, anchor or missing generated file fails. `diagrams-check` fails on drift. No rendering service with a public default.
- **ADR-0008.** Not affected.
- **ADR-0009 (public hygiene).** Generic names and reserved domains in the DSL. `docs-serve` binds to localhost. No deployment-specific diagram.
- **ADR-0010.** This dossier; the PR touches `.github/workflows/` and the dev container, so it also goes to the committee in `pr_review`.
- **ADR-0013.** Not applicable: building documentation is not running a connector. Stated so that no one adds a docs-only bypass to the server.
- **ADR-0002, 0004, 0005, 0011, 0012, 0014.** Not affected.

## 5. Dependencies

Development only. None enters a connector image.

- Option A/B/D: `zensical==0.1.6` and its transitive tree, pinned with hashes. Option C: `vitepress` exact version in `devDependencies` and the lockfile.
- Container: `structurizr/structurizr:2026.09.19@sha256:<digest>` for A; `2026.09.19-playwright@sha256:<digest>` for B or C.
- GitHub Action: `actions/setup-python@<40-char SHA>` (A, B, D).

## 6. Risks and rollback

| # | Risk | Mitigation |
|---|---|---|
| R1 | Zensical 0.x breaks or lacks a needed feature. | Exact pin; T1 before committing; fallback cost stated in §3.6. |
| R2 | Mermaid export of C4 views is hard to read. | T2; switch to B. |
| R3 | Mermaid JavaScript or fonts loaded from a CDN. | T3; `theme.font: false`; vendor the script if needed. |
| R4 | Generated files drift from the DSL. | Blocking `diagrams-check` CI job; generated header. |
| R5 | SVG export not reproducible in Docker (documentation contradicts itself). | T4 before choosing B or C. |
| R6 | Two language toolchains in one repository (A, B, D). | Python confined to `documentation/` and `.venv-docs`; recorded in ADR-0015. C avoids it at the cost of a heavy npm tree. |
| R7 | Existing Markdown has links or anchors the strict build rejects. | T1 lists them; fixes are part of this Story. |

**Rollback.** Delete the new files, the Make targets, the CI jobs and the dev container line. No runtime component depends on them.

## 7. Test plan

- `make docs-install` on a clean dev container: succeeds with `--require-hashes`.
- `make docs-build`: passes. Negative checks on a scratch branch, each must fail the build: a broken relative link; a broken anchor; a page that includes a generated diagram file that does not exist.
- `make diagrams-check`: passes after `make diagrams`; fails after editing `workspace.dsl` without regenerating; fails after deleting a generated file.
- **Offline rendering on a real page:** serve the built site and load `documentation/architecture/index.md` in a headless browser that aborts every non-local request; assert zero external requests and that both diagrams, the scripts and the fonts render.
- `make docs-serve`: reachable on `127.0.0.1` only.
- CI: `docs` and `diagrams-check` jobs green and required; repo-hygiene job still passes.
- `make security` passes on the new files.

## 8. Success criteria

- After `make docs-install docs-serve`, the whole `documentation/` tree is browsable without any manual install.
- The context and container views exist in one `workspace.dsl`, both appear in the site and are legible.
- The site renders with external requests blocked.
- A `workspace.dsl` change without regeneration fails CI.
- Every new dependency is pinned exactly (hash, lockfile or digest), and ADR-0015 is accepted.
- No public rendering service and no publication target is configured anywhere.

## 9. Questions for the owner

1. **Option:** A (recommended, conditional on T1–T3), B, C or D?
2. **Node only:** is "reuse only the Node tooling" a goal of the repository? If yes, C becomes the default and waits for the bootstrap Story.
3. Run the trials T1–T4 (and T5 if C stays in play) before the committee review?
4. Should `documentation/templates/` and `documentation/reviews/` appear in the site?
5. New ADR-0015, or an amendment to ADR-0006?

---

## Verdict

**Verdict**: `PASSED | REJECTED` · **Date**: YYYY-MM-DD · **Committee session**: `<8 hex>` · **Meeting**: `meeting#<n>`

**Blockers**:

**Owner decision**: <accepted / waiver with reasons>
