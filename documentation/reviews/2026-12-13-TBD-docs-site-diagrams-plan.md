# Plan — `<story id: to be created>` — Local documentation site with architecture diagrams

**Story**: `<to be created by the owner>` · **wp**: `wp#<n>` · **Issue**: #<n> · **Date**: 2026-12-13

> Draft written before the Story exists. The owner creates the Story (`make op-create-story`) and renames this file to `2026-12-13-<cvn_id>-docs-site-diagrams-plan.md` before the committee review.

## 1. Goal and scope

**Goal.** Give the repository a reproducible way to read `documentation/` as a browsable static site on the developer's machine, and a single, versioned source for the architecture diagrams (factory context, containers, connector anatomy) that renders inside that site.

**In scope**

- A static site generator configured over the existing `documentation/` folder, with no move of existing files.
- A diagram toolchain: one model source in the repository, rendered into the site.
- Exact-pinned, hash-checked Python tooling for the docs, installed in an isolated virtual environment.
- `make` targets: `docs-install`, `docs-build` (strict), `docs-serve`, `diagrams`.
- Dev container: the docs tooling is installed by `postCreateCommand`.
- A CI job that runs `make docs-build` (strict: broken links and missing pages fail the build).
- A first set of diagrams: C4 system context and container views of the factory (the architecture already described in `CLAUDE.md` and `documentation/design/factory.md`).

**Out of scope**

- Publishing the site anywhere (GitHub Pages, NAS, any host). ADR-0006 forbids publishing workflows; the site is built and served locally only.
- Any change to `core/`, `connectors/`, the connector Dockerfile or the runtime image.
- Diagrams of a specific deployment (real hostnames, tunnel, NAS): forbidden by ADR-0009.
- Rewriting existing documentation content.

## 2. Verified facts

Checked on 2026-12-13.

**Confirmed**

| Fact | Source |
|---|---|
| Latest `mkdocs` on PyPI is 1.6.1. | PyPI JSON API, `mkdocs` |
| Latest `mkdocs-material` on PyPI is 9.8.2; it requires `mkdocs>=1.6,<2`. | PyPI JSON API, `mkdocs-material` |
| Material for MkDocs is in maintenance mode: no new features; critical bugs and security fixes until 2027-05-05. | https://squidfunk.github.io/mkdocs-material/blog/2025/11/05/zensical/ |
| The Material team describes MkDocs 1.x as unmaintained and a supply-chain risk. MkDocs 2.0 (pre-release) drops the plugin system, uses TOML configuration with no migration path, and is incompatible with Material. | https://squidfunk.github.io/mkdocs-material/blog/2026/02/18/mkdocs-2.0 |
| Zensical is the successor by the Material team, MIT licensed, reads `mkdocs.yml` natively, supports only a subset of MkDocs plugins so far. Latest on PyPI: 0.1.6 (2026-12-08). It does not depend on the `mkdocs` package. | Same Zensical post; PyPI JSON API, `zensical` |
| Zensical renders Mermaid diagrams in the browser, enabled with a `pymdownx.superfences` custom fence. | https://zensical.org/docs/authoring/diagrams/ |
| `mkdocs-kroki-plugin` latest is 1.8.0 (2026-10-22). It requires `mkdocs>=1.5.0,<=1.6.1`, plus `properdocs`, `httpx`, `defusedxml`, `result`. Its default `server_url` is the public service `https://kroki.io` unless `KROKI_SERVER_URL` is set. | PyPI JSON API and README, `mkdocs-kroki-plugin` |
| Kroki's core image `yuzutech/kroki` includes the Structurizr renderer (`/structurizr` endpoint); Mermaid, BPMN and Excalidraw need companion containers. | https://docs.kroki.io/kroki/setup/install |
| Structurizr CLI and Lite are end of life, replaced by commands of a single tool (`local`, `export`, `validate`, ...). | https://docs.structurizr.com/eol |
| The Structurizr `export` command supports, among others, `plantuml`, `plantuml/c4plantuml`, `mermaid`, `static`, `json`. | https://docs.structurizr.com/export |
| The unified image is `structurizr/structurizr`, used as `docker run ... structurizr/structurizr export -w <file> -f <format> -o <dir>`. | Third-party ADR dated 2026-04-10: https://formulamonks.github.io/scaffoldizr/adrs/0003-unified-structurizr-docker |

**Assumed (to verify at implementation, before pinning)**

- The exact current tag and digest of `structurizr/structurizr` and its licence (Docker Hub is not reachable from the drafting environment; the image name comes from a third-party source, not from structurizr.com).
- Kroki latest release `v0.34.0` (dated 25 October, year read as 2026).
- Where Zensical and Material load the Mermaid JavaScript from (bundled or a CDN). If a CDN, the page fetches a third-party script at view time; see risk R3.
- `python3` and `venv` are available in the dev container base image (the current `postCreateCommand` already uses `pipx`).

**Could not verify**

- Zensical support for `mkdocs-kroki-plugin` (not listed in its documentation; assumed unsupported).
- What `properdocs` (a dependency of the Kroki plugin) is exactly: its PyPI metadata describes it as "Project documentation with Markdown" with MkDocs-like dependencies; it may be a fork of MkDocs. Its role in the plugin was not checked.

## 3. Approach

### 3.1 Options compared

**Site generator**

| | G1 — MkDocs 1.6.1 + Material 9.8.2 | G2 — Zensical 0.1.6 |
|---|---|---|
| Maturity | Mature, widely used | Young (0.x), active |
| Maintenance | MkDocs unmaintained; Material security fixes until 2027-05-05 | Maintained by the Material team |
| Plugins | Full ecosystem (Kroki plugin works) | Subset only |
| Exit cost | Forced migration within about 5 months | Low: reads the same `mkdocs.yml` |
| Python dependencies | Larger tree (Material extras, MkDocs) | Smaller tree, no `mkdocs` package |

**Diagrams**

| | D1 — Mermaid only | D2 — Structurizr DSL rendered by Kroki at build time | D3 — Structurizr DSL exported to Mermaid by `make diagrams` |
|---|---|---|---|
| Source | Mermaid blocks in each page | One `workspace.dsl` | One `workspace.dsl` |
| C4 model, one model / many views | No (Mermaid C4 is per-diagram) | Yes | Yes |
| Extra Python dependency | None | `mkdocs-kroki-plugin` + `properdocs`, `httpx`, `result`, `defusedxml` | None |
| Extra service at build time | None | A Kroki container must run during every build | None (Structurizr container only when diagrams change) |
| Leak risk | None | High if `KROKI_SERVER_URL` is missing: diagrams go to the public `kroki.io` | None |
| Works with G2 | Yes | Unverified, assumed no | Yes |
| Generated files | None | None | `.mmd` files committed, must stay in sync with the DSL |

### 3.2 Recommendation

**G2 + D3**, with D1 allowed for small ad-hoc diagrams (sequence diagrams in a design doc).

- D3 keeps one C4 model as source of truth, adds no Python dependency, needs no service during the build, and cannot send diagram content to a third party. The Structurizr container is used only by `make diagrams`, like `make obs-up` already uses Docker.
- G2 avoids starting on a toolchain that its own maintainers have announced will end in May 2027, and that is not affected by the MkDocs 2.0 break. Because G2 reads `mkdocs.yml` and D3 produces plain Mermaid, falling back to G1 is a one-line change in the requirements file if Zensical proves unstable.
- D2 is rejected: it pins the docs to MkDocs 1.x, adds four transitive packages and a running server to every build, and its default silently sends content to a public service (contrary to ADR-0007 and ADR-0009 unless guarded).

The generator choice is an owner decision (§9).

### 3.3 Files

| File | Change |
|---|---|
| `mkdocs.yml` (new) | `site_name`, `docs_dir: documentation`, navigation, `strict: true`, `pymdownx.superfences` Mermaid fence, `exclude_docs` for `templates/` and `reviews/` if the owner wants them out of the site. No `site_url` (nothing is published). |
| `documentation/requirements-docs.txt` (new) | Exact versions **with hashes** for the generator and its full dependency tree (generated once with `pip-compile --generate-hashes` in a throw-away environment; the tool itself is not added to the repository). |
| `documentation/architecture/workspace.dsl` (new) | C4 model: people, Claude, tunnel, `mcp-<connector>`, vendor API, collector, Loki, Grafana. Reserved names only (`example.invalid`). |
| `documentation/architecture/generated/*.mmd` (new, generated) | Output of `make diagrams`. Header comment: generated, do not edit. |
| `documentation/architecture/index.md` (new) | Pages embedding the generated views. |
| `Makefile` | `docs-install` (creates `.venv-docs`, `pip install --require-hashes`), `docs-build`, `docs-serve` (binds `127.0.0.1` only), `diagrams` (runs the pinned Structurizr image with the repository mounted read-only except the output folder), `diagrams-check` (re-exports to a temporary folder and diffs). |
| `.gitignore` | `.venv-docs/`, `site/`. |
| `.devcontainer/devcontainer.json` | `postCreateCommand` adds `make docs-install`. |
| `.github/workflows/ci.yml` | New `docs` job: `actions/setup-python` pinned by SHA, `make docs-install`, `make docs-build`. `diagrams-check` stays local unless the owner wants Docker in CI. |
| `CLAUDE.md` | Common commands section: the four new targets. |
| `README.md` | One line: how to read the docs locally. |
| `CHANGELOG.md` | Entry. |
| `documentation/adr/0015-documentation-toolchain.md` (new) + `index.md` | See §4. |

## 4. ADR check

- **ADR-0006 (minimal pinned dependencies).** Invariant 5 limits *runtime* dependencies; the docs toolchain is development-only and never enters the connector image, but the spirit of the ADR applies. Respected by: exact versions and hashes (`--require-hashes`), isolated venv, Structurizr image pinned by digest, the new CI action pinned by SHA, no publish step. A **new ADR-0015** is proposed to record the choice of a Python docs toolchain beside the Node project, the "no publication" rule for the site, and the "no external rendering service" rule.
- **ADR-0007 (no silent fallback).** `strict: true`: a broken link or missing page fails the build. `diagrams-check` fails if generated files drift from the DSL. No rendering service with a public default is used.
- **ADR-0008 (structured logs).** Not affected: no code in `core/` or `connectors/`.
- **ADR-0009 (public hygiene).** The DSL uses generic names and reserved domains. `docs-serve` binds to localhost. Diagrams never describe the real deployment.
- **ADR-0010 (process).** This dossier; the PR touches `.github/workflows/` and the dev container, so it also goes to the committee in `pr_review`.
- **ADR-0013 (observability fail-closed).** Not applicable: building documentation is not running a connector. Stated explicitly so that no one adds a docs-only bypass to the server.
- **ADR-0002, 0004, 0005, 0011, 0012, 0014.** Not affected.

## 5. Dependencies

Development only. None enters a connector image.

- Python: `zensical==0.1.6` (or, if the owner picks G1, `mkdocs==1.6.1` and `mkdocs-material==9.8.2`) and its transitive tree, all pinned with hashes. Justification: a browsable, link-checked view of the governance and design documentation, which is the main content of the repository today.
- Container: `structurizr/structurizr@sha256:<digest>`, used only by `make diagrams`.
- GitHub Action: `actions/setup-python@<40-char SHA>`.

## 6. Risks and rollback

| # | Risk | Mitigation |
|---|---|---|
| R1 | Zensical 0.x breaks or lacks a needed feature. | Exact pin; fall back to G1 by changing the requirements file only. |
| R2 | Material and MkDocs reach end of maintenance (if G1 is chosen). | Planned migration to Zensical before 2027-05-05, recorded in ADR-0015. |
| R3 | Mermaid JavaScript loaded from a CDN when viewing the site. | Verify at implementation; if so, vendor the script into `documentation/assets/` with a pinned hash, or accept it explicitly in ADR-0015 since the site is local only. |
| R4 | Generated `.mmd` files drift from the DSL. | `make diagrams-check`; generated header. |
| R5 | Structurizr export quality in Mermaid is lower than its native renderer. | Accept for now; `plantuml/c4plantuml` export kept as an alternative to evaluate. |
| R6 | Two language toolchains (Node + Python) in one repository. | Python confined to `documentation/` and `.venv-docs`; recorded in ADR-0015. |

**Rollback.** Delete the new files, the Makefile targets, the CI job and the dev container line. No runtime component depends on them.

## 7. Test plan

- `make docs-install` on a clean dev container: succeeds with `--require-hashes`.
- `make docs-build`: passes; then introduce a broken relative link in a scratch branch and check that the build fails.
- `make diagrams` then `make diagrams-check`: passes; edit the DSL without regenerating and check that it fails.
- `make docs-serve`: reachable on `127.0.0.1` only.
- CI `docs` job green on the PR; repo-hygiene job still passes (actions pinned by SHA).
- `make security` (secret scan) passes on the new files.

## 8. Success criteria

- A new contributor reads the whole `documentation/` tree in a browser after `make docs-install docs-serve`, without installing anything by hand.
- The factory C4 context and container views exist in one DSL file and appear in the site.
- Every new dependency is pinned exactly (with hash or digest), and ADR-0015 is accepted.
- No public rendering service and no publication target is configured anywhere.

## 9. Questions for the owner

1. **Generator:** Zensical 0.1.6 (recommended) or MkDocs 1.6.1 + Material 9.8.2?
2. **Diagrams:** D3, Structurizr DSL exported to Mermaid (recommended), or D2 with a self-hosted Kroki, or D1 Mermaid only?
3. Should `documentation/templates/` and `documentation/reviews/` appear in the site?
4. Should `diagrams-check` run in CI (needs Docker in the CI job) or stay a local pre-PR check?
5. Is a new ADR-0015 wanted, or should this be an amendment to ADR-0006?

---

## Verdict

**Verdict**: `PASSED | REJECTED` · **Date**: YYYY-MM-DD · **Committee session**: `<8 hex>` · **Meeting**: `meeting#<n>`

**Blockers**:

**Owner decision**: <accepted / waiver with reasons>
