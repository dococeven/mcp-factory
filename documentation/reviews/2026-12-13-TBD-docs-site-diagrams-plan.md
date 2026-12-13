# Plan — `<story id: to be created>` — Documentation server on the cluster with architecture diagrams

**Story**: `<to be created by the owner>` · **wp**: `wp#<n>` · **Issue**: #<n> · **Date**: 2026-12-13 · **Revision**: 3.1

> Draft written before the Story exists. The owner creates the Story (`make op-create-story`) and renames this file to `2026-12-13-<cvn_id>-docs-site-diagrams-plan.md` before the committee review.
>
> **Revision history.** R1: local site, Zensical + Structurizr → Mermaid. R2: owner review: SVG and VitePress variants, blocking drift check, offline test, scope and migration cost. R3: owner's new requirements: the documentation is **served from the owner's Kubernetes cluster** (ADR-0015, pending merge), and the diagrams must be **best in class**; the search for alternatives is widened beyond the four R2 candidates. R3.1: TeX direct (TikZ → SVG via dvisvgm) added to the comparison.

## 1. Goal and scope

**Goal.** Serve the repository's `documentation/` as a documentation site hosted on the owner's cluster, built from a tagged commit like the connectors, with architecture diagrams drawn from one versioned model, interactive (navigate from a context view into a container view, follow a relationship), readable offline, and checked in CI.

**In scope (first delivery)**

- A site generator over the existing `documentation/` folder, with no move of existing files.
- One architecture model in the repository; two views of the factory (system context, containers), embedded in the site.
- Exact-pinned docs tooling, checked in CI: strict build (links and anchors), model validation, drift check if anything is generated.
- A container image that serves the built site as static files, non-root, read-only root filesystem.
- A generic Helm chart (or an addition to the chart of ADR-0015), with host name, image digest and exposure as required private values.
- `make` targets: `docs-install`, `docs-build`, `docs-serve` (local preview, `127.0.0.1`), `docs-check`, `docs-image`.
- A site that renders with every external request blocked.

**Out of scope**

- The connector anatomy view (component level): follow-up Story once the first connector exists in code.
- Any workflow in this repository that builds, pushes or deploys the image (ADR-0006, ADR-0015 invariant 7).
- The cluster name, its domain, the registry, the namespace or the documentation host name, anywhere in this repository (ADR-0009, ADR-0015 invariant 5). They live in the owner's private values.
- Any change to `core/` or `connectors/`.

## 2. Verified facts

Checked on 2026-12-13. Versions from the npm registry and PyPI JSON APIs unless a link is given.

### 2.1 Site generators

| Tool | Latest | Facts that matter here |
|---|---|---|
| **Zensical** | 0.1.6 (2026-12-08), MIT, Python | Successor of Material for MkDocs; reads `mkdocs.yml`; validates links and anchors, `strict` fails the build ([validation](https://zensical.org/docs/setup/validation/)); `theme.font: false` removes Google Fonts ([fonts](https://zensical.org/docs/setup/fonts/)); Mermaid in the browser ([diagrams](https://zensical.org/docs/authoring/diagrams/)); subset of MkDocs plugins. |
| **MkDocs 1.6.1 + Material 9.8.2** | Python | Material: security fixes only until 2027-05-05 ([post](https://squidfunk.github.io/mkdocs-material/blog/2025/11/05/zensical/)); MkDocs 1.x unmaintained, 2.0 drops plugins ([post](https://squidfunk.github.io/mkdocs-material/blog/2026/02/18/mkdocs-2.0)). |
| **Backstage TechDocs** | `@techdocs/cli` 1.15.0, Apache-2.0 | Built on MkDocs: `mkdocs-techdocs-core` 2.0.0 pins `mkdocs<2` and `mkdocs-material==9.8.2`, so it inherits the MkDocs end of life; needs a Backstage instance to serve. |
| **Starlight (Astro)** | `@astrojs/starlight` 0.43.3 (2026-12-11) on `astro` 7.5.1, MIT, Node | Static output; Node toolchain like the rest of the repository; link and anchor validation via the community plugin `starlight-links-validator` 0.27.2; Mermaid via community plugins ([plugins](https://starlight.astro.build/resources/plugins)). Starlight itself is still 0.x. |
| **Docusaurus** | `@docusaurus/core` 3.10.2 (2026-07-10), MIT, Node/React | `onBrokenLinks` and `onBrokenAnchors` (since 3.1); official Mermaid theme ([diagrams](https://docusaurus.io/docs/markdown-features/diagrams)). Heavier React stack; MDX parsing is stricter than CommonMark. |
| **VitePress** | 1.6.4 stable (2025-08-05, Vite 5); 2.0.0-alpha.21, MIT, Node | `srcDir` reads `documentation/` in place; dead links fail by default ([config](https://vitepress.dev/reference/site-config)); local search ([search](https://vitepress.dev/reference/default-theme-search)). Stable line is 16 months old. |
| Sphinx 9.2.0, Hugo, mdBook | | Screened out without deep checks: Sphinx is centred on reStructuredText/MyST; Hugo and mdBook need front matter or a `SUMMARY.md` that the current files do not have. |

### 2.2 Diagram tools

| Tool | Latest | Facts that matter here |
|---|---|---|
| **LikeC4** | `likec4` 1.61.1 (2026-11-23), MIT, Node | One model, many views (C4-like DSL, custom element kinds). CLI: static site build, live preview, `validate` and `format` for CI, export PNG/JPEG (Playwright), generate Mermaid, D2, PlantUML, DOT, React, Web Components ([CLI](https://likec4-docs-astro.pages.dev/tooling/cli)). Vite plugin with `likec4:react` and `likec4:webcomponents`, **documented for Astro with Starlight**; Web Components for Docusaurus and MkDocs ([Vite plugin](https://likec4-docs-astro.pages.dev/tooling/vite-plugin)). `mkdocs-likec4` 1.2.2 (2026-06-20, Apache-2.0) for MkDocs ([PyPI](https://pypi.org/project/mkdocs-likec4/)). VS Code extension. |
| **Structurizr** | `structurizr/structurizr:2026.09.19` | Reference C4 implementation. CLI and Lite are end of life, replaced by commands of one tool ([EOL](https://docs.structurizr.com/eol)). Exports Mermaid, PlantUML, static site, JSON ([export](https://docs.structurizr.com/export)). All commands free **except `server`** ([binaries](https://docs.structurizr.com/binaries)), which is licensed from £300 per month for 1–20 users ([pricing](https://docs.structurizr.com/server/pricing)). SVG export in Docker: the docs contradict each other (see R2). |
| **D2** | `@terrastruct/d2` 0.3.0 (npm wrapper), MPL-2.0, Go binary | The TALA layout engine became open source (MPL-2.0) and is bundled from D2 0.9.0 ([announcement, 2026-09-07](https://d2lang.com/blog/tala-is-open-source/)). Produces very polished static SVG. One file per diagram: no shared model across views. |
| **IcePanel** | SaaS | Cloud product; no self-hosted edition on the pricing page, only a single-tenant hosted environment on the Enterprise plan ([pricing](https://icepanel.io/pricing)). Exports PNG, PDF, JSON, HTML; no diagrams-as-code. |
| **Mermaid** | | Rendered in the browser; C4 support is per-diagram and experimental; no shared model. |
| **TeX direct (TikZ → SVG)** | dvisvgm 3.6 (CTAN, 2026), TeX Live | Owner's question in R3. TikZ drawn by hand, compiled with the `standalone` class, converted to SVG by dvisvgm, which embeds the TeX fonts or turns glyphs into paths for viewers without SVG fonts ([CTAN](https://ctan.org/ctan-ann/pkg/dvisvgm)). Best typographic quality of all options; fully offline; output is plain SVG usable by any generator. No C4 library in TeX Live was verified; layout is manual (coordinates or `positioning`), one file per figure. Build needs a TeX Live image (several GB for the full scheme; a pinned minimal scheme plus TikZ and dvisvgm would be smaller, to verify). |
| **Kroki** | `yuzutech/kroki` | Rendering server; its MkDocs plugin pins `mkdocs<=1.6.1` and defaults to the public `kroki.io`. |

### 2.3 Cluster (from the ADR-0015 branch, not yet merged)

- Connectors run in a dedicated namespace with default-deny NetworkPolicy, non-root, read-only root filesystem, no service account token; generic Helm chart in this repository, private values elsewhere; image built from a tagged commit outside this repository and pulled by digest.
- ADR-0015 invariant 1 says the namespace is used by mcp-factory only; its ingress rule allows traffic to *the connector port*. A docs server is not a connector, so whether it shares that namespace is an open question (§9).

### 2.4 Assumed or not verified

- LikeC4 rendering with no external request (fonts, scripts) — trial T1.
- LikeC4 SVG export: not listed by the CLI page (PNG/JPEG only); SVG is not needed if views are embedded as interactive components.
- Ilograph and other commercial tools: not checked; excluded by the self-hosting requirement unless the owner asks.
- Whether ADR-0013 (no run without the observability chain) applies to a static documentation server.

## 3. Approach

### 3.1 What "best in class diagrams" means here

Criteria used to rank the diagram tools: (1) one model, many views, no duplicated elements; (2) interactive in the site: zoom, click an element to open its detail view, follow a relationship; (3) automatic layout of professional quality, overridable; (4) diagrams as code, reviewable in a PR, validated in CI; (5) self-hosted, no third-party service, renders offline; (6) open licence, active project.

| | LikeC4 | Structurizr (free commands) | D2 + TALA | TeX (TikZ → SVG) | IcePanel |
|---|---|---|---|---|---|
| 1 Shared model | Yes | Yes (reference C4) | No | No (shared styles only, via a `.sty`) | Yes |
| 2 Interactive in the site | Yes (React / Web Components) | Only in Structurizr's own UI; static exports in a site | No (static SVG) | No (static SVG; links possible with `hyperref`, to verify) | In its SaaS |
| 3 Layout | Good, auto + manual | Good in its UI; Mermaid export loses quality | Best automatic static layout | Manual; best typography | Good, manual |
| 4 Code, CI | DSL, `validate` | DSL, `validate` | DSL | TeX source; compile errors fail CI | No |
| 5 Self-hosted, offline | Yes (to verify) | Yes | Yes | Yes | **No** |
| 6 Licence, activity | MIT, monthly releases | Free commands; server paid | MPL-2.0 | LPPL/GPL, very stable | Commercial |

**LikeC4 is the only tool that meets all six criteria.** Structurizr stays the reference for strict C4 semantics, but its interactive experience is in its own server, which is licensed per month. D2 is the best automatic layout for static figures. **TeX/TikZ gives the finest typographic result and is the most durable format**, but every view is drawn by hand with manual coordinates: the same element appears in several files, nothing checks that two views agree, and a model change means editing each figure. It suits a few curated figures (for example a paper-quality overview), not the living architecture model. IcePanel fails the self-hosting requirement.

**TeX alongside LikeC4.** Both can coexist: LikeC4 for the model and its interactive views, TikZ → SVG for a small number of hand-crafted figures embedded as images. That adds a TeX Live build stage and an `svg-check` drift job like R2's `diagrams-check`; proposed only if the owner wants such figures in the first delivery (§9).

### 3.2 Candidates

| | **E — Starlight + LikeC4 (Vite plugin)** | **F — Zensical + LikeC4 (Web Components)** | **A — Zensical + Structurizr → Mermaid** (R2 choice) | **G — Docusaurus + LikeC4 (Web Components)** |
|---|---|---|---|---|
| Diagrams | Interactive, documented integration | Interactive, integration to prove | Static Mermaid, export loss | Interactive, documented path |
| Toolchain | Node only, as the repository | Python + Node | Python + Docker | Node only |
| Link and anchor check | Community plugin | Built in | Built in | Built in |
| Maturity | Astro 7 stable; Starlight 0.x | Zensical 0.x | Zensical 0.x | Mature (3.x) |
| Fit with `documentation/` | Needs frontmatter `title` or a loader; to test (T2) | Reads plain Markdown | Reads plain Markdown | MDX strictness; to test |

Rejected with reason: MkDocs + Material and Backstage TechDocs (MkDocs end of life; TechDocs also needs a Backstage instance); VitePress (stable line 16 months old, 2.0 alpha); Structurizr server (licence cost for one owner, and a second application to operate); IcePanel (SaaS); TeX/TikZ as the main tool (no shared model, manual layout of every view; kept as an optional complement, §3.1); Kroki at build time (public default, MkDocs pin); D2 as the main tool (no shared model).

### 3.3 Recommendation (conditional)

**E — Starlight + LikeC4**, provided trials T1–T3 pass.

- It is the only combination where the best diagram tool has a documented integration with the generator, and the whole toolchain is Node, like the rest of the repository, with one lockfile and one install command.
- The architecture model (`.c4` files) is generator-neutral: if Starlight fails T2, **G** (Docusaurus) or **F** (Zensical) reuse the same model through Web Components.
- **A** remains the fallback if LikeC4 fails T1.

The choice is the owner's (§9).

### 3.4 Serving on the cluster

- **Build.** `make docs-build` produces a static folder. `make docs-image` builds a minimal image from the tagged commit: an unprivileged static web server (for example `nginxinc/nginx-unprivileged`, pinned by digest; to be chosen in implementation), listening on a non-privileged port, read-only root filesystem with an `emptyDir` for temporary files, no shell needed at run time. The owner pushes it to the private registry; nothing in this repository pushes it.
- **Deploy.** Generic chart values: host name, image digest, exposure mode, all required with no default. Same pod hardening as ADR-0015 invariant 4. NetworkPolicy: ingress only from the ingress controller to the docs port; **no egress at all** (a static site needs none, not even DNS).
- **Exposure.** Open decision (§9): the content is already public on GitHub, but a public site is a publication. Options: public; restricted to the owner's private network; behind the identity provider in front of the ingress.
- **Observability.** Access logs go to stdout and are collected like other pods. Whether ADR-0013's fail-closed gate applies to a static server is for the committee (§9).

### 3.5 Files (option E)

| File | Change |
|---|---|
| `documentation/architecture/*.c4` (new) | LikeC4 model: user, Claude, ingress, `mcp-<connector>`, vendor API, collector, Loki, Grafana. Generic names only. Two views: context, containers. |
| `docs-site/` (new) | Astro + Starlight project: `astro.config.mjs` with the content collection pointing at `../documentation`, `starlight-links-validator`, LikeC4 Vite plugin, a small `.astro` wrapper around `LikeC4View`. No Google Fonts, no analytics, no external script. |
| `package.json` / lockfile | Exact versions (ADR-0006 invariant 1); created by the bootstrap Story, so this Story comes after it or creates a separate `docs-site/package.json` with its own lockfile (§9). |
| `docs-site/Dockerfile` (new) | Multi-stage: build with the pinned Node image, serve with the pinned unprivileged web server. |
| `deploy/chart/` | Docs Deployment, Service, Ingress and NetworkPolicy templates, or a separate chart (§9). Sensitive path (ADR-0015 invariant 11). |
| `Makefile` | `docs-install`, `docs-build`, `docs-serve`, `docs-check` (`likec4 validate`, strict build, link check), `docs-image`. |
| `.github/workflows/ci.yml` | Job `docs`: install, `make docs-check`, `make docs-build`. No image build, no push. |
| `documentation/runbooks/deploy-docs.md` (new) | Build, push, deploy, exposure checks; no address. |
| `CLAUDE.md`, `README.md`, `CHANGELOG.md` | Commands and one-line pointer. |
| `documentation/adr/0016-documentation-site.md` (new) + index | See §4. (ADR-0015 is taken by the cluster decision.) |

### 3.6 Trials before the committee review

Throw-away spikes on a scratch branch, nothing merged. Each writes a result (pass/fail, versions, screenshot) into §10 of this dossier.

| # | Trial | Pass condition |
|---|---|---|
| T1 | LikeC4 model of the two views, built and served | Both views legible; click-through from context to containers works; zero external requests with the network blocked |
| T2 | Starlight over `documentation/` in place, with `starlight-links-validator` | Build result; list of files needing frontmatter or link fixes; anchors checked |
| T3 | LikeC4 view embedded in a Starlight page via the Vite plugin | Interactive view inside the page; build reproducible from the lockfile |
| T4 | Static image: build, run as non-root with read-only root filesystem, no egress | Site served; container starts with no writable path except `emptyDir` |
| T5 (fallback only) | Zensical + LikeC4 Web Components; Structurizr SVG export with the `-playwright` image | Only if E fails |

T1–T4 can run in a cloud container; the cluster deployment itself is the owner's, following the new runbook.

### 3.7 Migration cost if the generator must change later

The model (`.c4`) and the Markdown stay; what changes is the site project, its lockfile, the Make targets, the CI job, the Markdown extensions in use and the image's build stage. Keeping pages close to CommonMark and diagrams in LikeC4 is what keeps that cost bounded.

## 4. ADR check

- **ADR-0006.** Exact versions and lockfile; base images pinned by digest; no workflow builds or pushes the image; new dependencies are development-only and the served image contains only static files and the web server. A new **ADR-0016** records: generator and diagram tool, site served from the cluster, no external resource at view time, exposure rule.
- **ADR-0007.** Strict build, `likec4 validate`, link and anchor check: any failure stops the build.
- **ADR-0009 / ADR-0015 invariant 5.** No cluster name, domain, registry, namespace or host name in this repository; generic names and reserved domains in the model.
- **ADR-0010 / ADR-0012.** This dossier; the PR touches `deploy/`, `.github/workflows/` and adds a Dockerfile, so it also needs a committee `pr_review`.
- **ADR-0013.** To decide: does a static documentation server need the fail-closed observability gate? Proposal: no gate, access logs to stdout, documented as an explicit exception in ADR-0016.
- **ADR-0015.** Pending merge; this Story depends on it. Pod hardening of invariant 4 and private values of invariants 5–6 applied as-is.
- **ADR-0002, 0004, 0005, 0008, 0011, 0014.** Not affected (ADR-0004 covers connectors; the docs exposure decision is in §9).

## 5. Dependencies

Development only for the build; the served image holds static files and a web server.

- npm, exact versions: `astro`, `@astrojs/starlight`, `starlight-links-validator`, `likec4`, and React if the Vite plugin needs it (to confirm in T3).
- Images: a pinned Node image for the build stage; a pinned unprivileged static web server for the run stage.
- No new Python dependency in option E.

## 6. Risks and rollback

| # | Risk | Mitigation |
|---|---|---|
| R1 | Starlight 0.x or LikeC4 monthly releases break the build. | Exact pins and lockfile; upgrades are their own Story. |
| R2 | Starlight needs frontmatter in every page or rejects existing links. | T2; fixes in this Story, or fall back to G or F with the same model. |
| R3 | LikeC4 loads fonts or scripts from a CDN. | T1 with the network blocked; vendor what is needed. |
| R4 | A public docs site becomes an attack surface on the shared cluster. | Static files only, no egress, ADR-0015 pod hardening, exposure decided by the owner. |
| R5 | ADR-0015 changes before merge. | This Story starts after ADR-0015 is merged. |
| R6 | Node toolchain grows (Astro, Vite, React). | Development-only; `npm audit` in CI; served image contains none of it. |

**Rollback.** Delete the ingress route, scale the Deployment to zero; remove the site project, chart templates, Make targets and CI job. No connector depends on them.

## 7. Test plan

- `make docs-install` from the lockfile on a clean dev container.
- `make docs-check`: passes; each of these must fail it on a scratch branch: a broken link, a broken anchor, an invalid `.c4` model, a view id referenced in a page that does not exist.
- Offline rendering on a real page: load the containers view page in a headless browser that aborts every non-local request; assert zero external requests and an interactive view.
- Image: runs as non-root, read-only root filesystem; serves the site; `curl` from inside the pod to any external address fails (no egress).
- Cluster (owner, runbook): reachable only through the chosen exposure; NetworkPolicy denies egress; no host name in the repository (`make security` and the forbidden-strings hook).

## 8. Success criteria

- The documentation is served from the cluster at the private host name, built from a tagged commit, image pulled by digest.
- The context and container views come from one model, are interactive in the site and render with external requests blocked.
- CI fails on a broken link or anchor or an invalid model.
- No cluster identifier, host name or registry appears in the repository.
- ADR-0016 accepted.

## 9. Questions for the owner

1. **Option:** E Starlight + LikeC4 (recommended, conditional on T1–T3), G Docusaurus + LikeC4, F Zensical + LikeC4, or A Zensical + Structurizr?
2. **Exposure:** public, private network only, or behind the identity provider?
3. **Namespace:** the mcp-factory namespace of ADR-0015 (its invariants then need a docs exception) or a separate namespace for the docs?
4. **Chart:** add the docs to the ADR-0015 chart or a separate chart?
5. **ADR-0013:** accept a static docs server without the fail-closed observability gate?
6. **Ordering:** wait for the bootstrap Story's `package.json`, or give the site its own `docs-site/package.json` and lockfile?
7. Run trials T1–T4 before the committee review?
8. Should `documentation/templates/` and `documentation/reviews/` appear in the site?
9. **TeX:** add hand-drawn TikZ → SVG figures beside the LikeC4 views in the first delivery, or later if needed?

---

## Verdict

**Verdict**: `PASSED | REJECTED` · **Date**: YYYY-MM-DD · **Committee session**: `<8 hex>` · **Meeting**: `meeting#<n>`

**Blockers**:

**Owner decision**: <accepted / waiver with reasons>
