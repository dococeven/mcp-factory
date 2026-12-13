# Plan — `<story id: to be created>` — Documentation server on the cluster with architecture diagrams

**Story**: `<to be created by the owner>` · **wp**: `wp#<n>` · **Issue**: #<n> · **Date**: 2026-12-13 · **Revision**: 4.3

> Draft written before the Story exists. The owner creates the Story (`make op-create-story`) and renames this file to `2026-12-13-<cvn_id>-docs-site-diagrams-plan.md` before the committee review.
>
> **Revision history.**
> R1: local site, Zensical + Structurizr → Mermaid.
> R2: owner review: SVG and VitePress variants, blocking drift check, offline test, scope and migration cost.
> R3: site served from the owner's cluster (ADR-0015, pending merge); best-in-class diagrams; wider search. R3.1: TeX/TikZ → SVG added.
> R4: owner review of R3.1. R3 wrongly stated that Structurizr's interactivity needs its paid server; the free `export -format static` produces an interactive viewer. Corrected, and Structurizr is back in the comparison. Three integrations are now tested on the same views with the same reading scenario; the reading scenario becomes an acceptance criterion; CI, cluster and delivery gaps closed; §10 added.
> R4.1: owner review of R4 (verdict: run the trials, reserve deployment approval). The tested journey now goes to the dynamic view with a link copied from the interface; the delivered artefact's digest is verified per release, including OCI index vs platform manifest; the no-external-request check covers the whole generated site; the site scope is decided before T2.
> R4.2: owner review of R4.1 and trials T3–T5 completed. Evidence moves the recommendation from I1 to **I2** (§3.3), and shows that Zensical removes the three Starlight adaptations of T2. I3's Docker dependency in CI, the root build context, the home page, the Content-Security-Policy and the dormant CDN strings are now explicit.
> R4.3: owner review of R4.2; the plan is aligned on **Zensical + I2**: `.c4` sources and `/architecture/` excluded from the generator, three-stage image with both runtimes pinned, CI/image parity for Python and Node, Starlight leftovers removed, full keyboard journey on I2 recorded.

## 1. Goal and scope

**Goal.** Serve `documentation/` as a documentation site hosted on the owner's cluster, built from a tagged commit, in which a reader **understands** the factory's architecture, **explores** it, and can rely on the deployed site to keep its guarantees (private exposure, no external request, the image that was tested is the image that runs).

**In scope (first delivery)**

- A site generator (Zensical) over the existing `documentation/` folder. Existing pages stay plain Markdown, in place, unchanged; one new page, `documentation/index.md`.
- The architecture viewer (LikeC4 static build) served under `/architecture/`, linked from the pages; the model sources are not part of the generated site.
- One architecture model in the repository and **three views**: factory system context, containers, and one dynamic view, "a tool call", reached from the relationship Claude → connector (see §3.4).
- Each view meets the C4 checklist ([c4model.com](https://c4model.com/diagrams/checklist)): title, stated type and scope, legend, every element named with its purpose and technology, every arrow labelled in its direction with its protocol.
- The reading scenario of §8 as an acceptance criterion, on desktop, on a narrow screen and with the keyboard.
- One CI entry point, `make docs-check`: validate the model, build once, run a browser test on that output.
- A static image served on the cluster, privately, in its own namespace and Helm release; a runbook that ties the running digest to the tested commit.

**Out of scope**

- The connector anatomy view (component level): follow-up Story once the first connector exists in code.
- TeX/TikZ figures: kept for a separate editorial need, not this delivery.
- Any workflow in this repository that builds, pushes or deploys the image (ADR-0006, ADR-0015 invariant 7).
- The cluster name, its domain, registry, namespaces or the documentation host name, anywhere in this repository (ADR-0009, ADR-0015 invariant 5).
- Any change to `core/` or `connectors/`.

## 2. Verified facts

Checked on 2026-12-13. Versions from the npm registry and PyPI JSON APIs unless a link is given.

### 2.1 Site generators

| Tool | Latest | Facts that matter here |
|---|---|---|
| **Starlight (Astro)** | `@astrojs/starlight` 0.43.3 (2026-12-11) on `astro` 7.5.1, MIT, Node | Static output; Node like the repository; link and anchor validation via the community plugin `starlight-links-validator` 0.27.2 ([plugins](https://starlight.astro.build/resources/plugins)); content collections can load Markdown from a folder ([content collections](https://docs.astro.build/en/guides/content-collections/)). Starlight is 0.x. |
| **Zensical** | 0.1.6 (2026-12-08), MIT, Python | Reads `mkdocs.yml`; strict link and anchor validation ([validation](https://zensical.org/docs/setup/validation/)); `theme.font: false` ([fonts](https://zensical.org/docs/setup/fonts/)). 0.x. |
| **Docusaurus** | 3.10.2 (2026-07-10), MIT | `onBrokenLinks`, `onBrokenAnchors`; Mermaid theme. MDX stricter than CommonMark. |
| MkDocs 1.6.1 + Material 9.8.2; Backstage TechDocs; VitePress 1.6.4 / 2.0 alpha | | Rejected in R3: MkDocs end of life ([post](https://squidfunk.github.io/mkdocs-material/blog/2026/02/18/mkdocs-2.0)), TechDocs built on it, VitePress stable line 16 months old. |

### 2.2 Diagram tools

| Tool | Latest | Facts that matter here |
|---|---|---|
| **LikeC4** | `likec4` 1.61.1 (2026-11-23), MIT | One model, many views, dynamic views. CLI: `build` (static viewer app), `validate`, `format`, PNG export, code generation ([CLI](https://likec4-docs-astro.pages.dev/tooling/cli)). Embedding: static site with per-view iframe or web-component snippets from its Share dialog; `likec4 gen webcomponent`; Vite plugin `likec4:react` for Astro ([embed](https://likec4.dev/tooling/embed/), [Vite plugin](https://likec4.dev/tooling/vite-plugin/)). The official Astro example uses an **MDX page and a client-hydrated React component**. A relationship's `navigateTo` opens a **dynamic view**; relationships carry title, Markdown description, technology, links ([relationships](https://likec4.dev/dsl/relationships/)). Deep-link URL format not documented on the embed page (trial). |
| **Structurizr** | `structurizr/structurizr:2026.09.19` | **Free** `export -format static` produces a static, interactive diagram viewer: double-click navigation between views, zoom, diagram key, tooltips, perspectives, animation, element descriptions and metadata. Documentation and decisions are stripped. Embedding by `<iframe src="index.html?diagram=<key>">` plus `js/structurizr-embed.js`. Two addressing forms, both observed in T3: the **query parameter `?diagram=` selects the initial view of an embed**; the **standalone viewer keeps the current view in the URL hash** (`#SystemContext`, `#ToolCall`); the intro modal is turned off with `structurizr.introduction=false` ([static site](https://docs.structurizr.com/export/static-site), [commands](https://docs.structurizr.com/commands)). Only `server` is licensed ([binaries](https://docs.structurizr.com/binaries)). Not documented: external resources loaded by the viewer, whether static export needs Playwright, input/output flags (trial). |
| D2 + TALA | MPL-2.0 | Best automatic static layout ([TALA open source](https://d2lang.com/blog/tala-is-open-source/)); no shared model. |
| TeX/TikZ → SVG | dvisvgm 3.6 | Best typography; manual layout, no shared model ([CTAN](https://ctan.org/ctan-ann/pkg/dvisvgm)). Out of scope (§1). |
| IcePanel | SaaS | No self-hosted edition ([pricing](https://icepanel.io/pricing)). Excluded. |

### 2.3 Cluster (ADR-0015 branch, not yet merged)

- Dedicated namespace with default-deny NetworkPolicy; pods non-root, read-only root filesystem, no service-account token; generic chart here, private values elsewhere; image built from a tagged commit outside this repository, pulled by digest.
- ADR-0015 invariant 1 reserves its namespace for mcp-factory connectors, and its ingress rule targets the connector port. A separate namespace and Helm release for the docs avoid amending those invariants (§3.6).

### 2.4 To be settled by trials (§3.5)

- External requests made by the LikeC4 viewer, the LikeC4 React component and the Structurizr static viewer.
- LikeC4 and Structurizr deep-link behaviour after reload, back button, keyboard and narrow screen.
- Starlight over the existing `documentation/` without rewriting pages.
- Whether Structurizr static export runs in the plain image or needs the Playwright variant.

## 3. Approach

### 3.1 Criteria for "best in class"

(1) one model, many views; (2) interactive exploration inside the site; (3) layout quality; (4) diagrams as code, validated in CI; (5) self-hosted, no external request; (6) open licence, active project; and, from R4, (7) **the reading scenario of §8 passes**.

| | LikeC4 | Structurizr (free static export) | D2 + TALA | TeX/TikZ | IcePanel |
|---|---|---|---|---|---|
| 1 Shared model | Yes | Yes (reference C4) | No | No | Yes |
| 2 Interactive in the site | Yes: embedded component or static viewer | Yes: static viewer, embedded by iframe | No | No | SaaS only |
| 3 Layout | Auto + manual | Auto; manual layout needs the JSON workspace | Best static | Manual | Manual |
| 4 Code, CI | `validate` | `validate` | Yes | Compile | No |
| 5 Self-hosted, offline | To verify | To verify | Yes | Yes | **No** |
| 6 Licence, activity | MIT, monthly | Free commands; server paid | MPL-2.0 | Stable | Commercial |
| 7 Reading scenario | Trial | Trial | n/a | n/a | n/a |

**Correction of R3.** LikeC4 is **not** the only tool meeting criteria 1–6: Structurizr's free static export does too, subject to the same offline verification. LikeC4 and Structurizr are both finalists; D2, TikZ and IcePanel are not.

### 3.2 Three integrations, same views, same scenario

| | **I1 — LikeC4 embedded in a page** | **I2 — LikeC4 static viewer under `/architecture/`** | **I3 — Structurizr static export** |
|---|---|---|---|
| How | Vite plugin; one MDX page with a client-hydrated React component; a ~30-line wrapper keeps the view in the URL hash (public `ReactLikeC4` API, `onNavigateTo`) and the font is self-hosted (`injectFontCss={false}` + `@fontsource-variable/ibm-plex-sans`) | `likec4 build --use-hash-history --base /architecture/` copied into the image; docs pages link to views (`/architecture/#/view/<id>/`) | `export -format static` copied under `/architecture-structurizr/`; standalone, or embedded by iframe |
| Generator coupling | Astro/Starlight only (Vite plugin, React island, MDX) | None: any generator, plain links | None |
| CI profile of `docs-check` | Node | Node | **Node + Docker**: `validate` and `export` run the `structurizr/structurizr` image in the CI job (or Java 21 with the `.war`), which changes the `docs` job's runtime profile |
| T3 result | Pass **with the wrapper**; without it, no shareable link and a CDN font | **Pass natively** (one build flag) | Partial: see §10 |

Whatever the generator, the site reads `documentation/` at the repository root (Zensical: `docs_dir`; Starlight would also need a symlink), so the image's **build context is the repository root**, not `docs-site/` (§3.9).

### 3.3 Recommendation (after trials, R4.2)

**I2 — LikeC4 static viewer**, linked from the documentation, is now the recommended integration.

- It passed the full reading journey, the copied link in a new tab, Back, keyboard reachability and 390 px width **with no code of ours**, only a build flag; I1 reached the same result only through a wrapper and a self-hosted font, and its diagrams are cramped inside the content column (dynamic view labels unreadable without zooming at desktop width).
- It is independent of the site generator, which keeps the generator decision reversible.
- **I3 stays a finalist on C4 semantics but loses on exploration**: no link from a relationship to the dynamic view (the dynamic view is reached by arrow keys or the Space quick navigation), no Tab-focusable diagram controls, and the copied address of an embedded iframe does not carry the view. Unreadable at 390 px with the left-to-right layout.

**Generator.** With I2 the generator only serves Markdown, and **Zensical serves the existing corpus with zero adaptations** (titles from H1, `.md` links resolved, strict link and anchor validation, no symlink), where Starlight needed a custom loader, two remark plugins, `@astrojs/markdown-remark` and a symlink. Recommended: **Zensical + I2**. Trade-off for the owner: two toolchains (Python for the site, Node for `likec4`) versus Node only with Starlight's adaptations (§9).

### 3.4 Decisions that remove ambiguities

- **"Follow a relationship".** The first delivery includes a third view: a dynamic view "a tool call" (Claude → ingress → connector → vendor API, and the connector → collector event), reached from the relationship Claude → connector via `navigateTo` in LikeC4, and from the containers view by double-click in Structurizr. A relationship's own details (description, technology) are also shown where the tool allows. If the owner prefers two views, this item and its scenario step are removed.
- **"Markdown in place".** Existing pages stay `.md`, unchanged except for fixes the link check demands. No MDX. T2 produced the inventory of every page, link, anchor and attachment that needs a change; with Zensical that inventory is empty (§10).

### 3.5 Trials before the committee review

Throw-away spikes on a scratch branch, nothing merged. Each fills its row in §10.

| # | Trial | Pass condition |
|---|---|---|
| T1 | One model (LikeC4 `.c4`, and the same in Structurizr DSL) of the three views | Both models validate; each view meets the C4 checklist |
| T2 | Starlight over the **decided scope** of `documentation/`, with `starlight-links-validator` | Inventory of pages, links, anchors, attachments needing a change; no page rewritten; the list of retained source files equals the list of generated routes and files; the search index contains only retained pages |
| T3 | I1, I2, I3 built and served | §8 reading scenario passes, on desktop, 390 px wide, keyboard only; deep link survives reload; back button returns to the previous view or page |
| T4 | Browser test on each built output with request interception | Number of external request attempts **counted and equal to 0** |
| T5 | Static image | Runs non-root with read-only root filesystem; serves the site; started and probed by digest |

T1–T5 run in a cloud container. The cluster tests (§3.6) are the owner's, in the runbook.

### 3.6 Serving on the cluster

- **Exposure.** Recommended: **private**, reachable only from the owner's private network or through the identity provider, final choice by the owner (§9). The content is public on GitHub, but the site would reveal the deployment's host name.
- **Namespace and release.** A dedicated namespace and an independent Helm release for the docs, subject to the final ADR-0015. NetworkPolicy: ingress only from the ingress controller to the docs port; **no egress**.
- **Image.** Three stages, each base image pinned by digest: (1) **Python** with the hash-pinned Zensical requirements, `zensical build --strict`; (2) **Node** with the lockfile, `likec4 validate` then `likec4 build --use-hash-history --base /architecture/`; (3) **unprivileged static web server**, which receives the site from stage 1 and the viewer from stage 2 under `/architecture/`. Serving stage: non-privileged port, read-only root filesystem, `emptyDir` for temporary files. OCI labels carry the commit SHA (`org.opencontainers.image.revision`) and the tag. Optional provenance attestation at build time ([Docker provenance](https://docs.docker.com/build/metadata/attestations/slsa-provenance/)).
- **Cluster checks in the runbook (owner).**
  - Authorised access works; access from an unauthorised source is refused for the HTML pages, **the static assets and the search index** (Zensical's `search.json`, and the viewer's assets under `/architecture/`), not only the home page.
  - Egress denial checked from an ephemeral debug container attached to the docs pod (`kubectl debug`), which shares the pod's network and therefore its policy; the served image may not contain `curl`, so a failure from inside it would prove nothing.
  - The NetworkPolicy is checked against the cluster's network plugin (a policy that is not enforced protects nothing), with a positive control from an unrestricted pod, as in the ADR-0015 runbook ([NetworkPolicy](https://kubernetes.io/docs/concepts/services-networking/network-policies/)).

### 3.7 Delivery and rollback

For **each release**, the runbook:

1. resolves the tag to a commit (`git rev-parse <tag>^{commit}`) and builds from that commit;
2. pushes to the private registry and records the published digest, noting whether it names an **OCI index** or a single-platform manifest ([index and platform digests](https://docs.docker.com/dhi/explore/security-concepts/digests));
3. **pulls the image by that digest** and runs the start-up and serving test on the pulled image, not on the local build;
4. deploys with the Deployment's image set to `<repository>@<digest>` and checks that reference in the applied Deployment;
5. checks the running pod: its reported image ID equals the published digest, or, if that digest is an index, equals the manifest digest the index lists for the pod's node platform.

T5 before the committee only qualifies the container design; it does not stand for any release.
- **Routine rollback**: redeploy the previous digest with its Helm values (the runbook keeps the last known-good pair). **Withdrawal**: delete the ingress route, then scale to zero.

### 3.8 Migration cost

If the generator changes, the model and the Markdown stay; the site project, lockfile, Make targets, CI job, Markdown extensions in use and image build stage change. I2 and I3 are the cheapest to migrate because the viewer is generator-independent.

### 3.9 Files (Zensical + I2)

| File | Change |
|---|---|
| `documentation/index.md` (new) | Home page: none exists today, so `/` is a 404 (T2). Links to the architecture views. |
| `documentation/architecture/*.c4` (new) | LikeC4 model and three views; generic names only. **Excluded from the site** (below): never copied, never indexed. |
| `mkdocs.yml` (new, root) | `docs_dir: documentation`, `strict: true`, `validation` (`invalid_links`, `invalid_link_anchors`), `theme.font: false`, `exclude_docs: templates/ reviews/ architecture/`. Excluding `architecture/` keeps the `.c4` sources out and leaves the `/architecture/` path free for the viewer (verified in T2-Z: no `.c4` in the output, no generated `/architecture/`). |
| `docs-site/requirements.txt` (new) | Zensical and its tree, exact versions **with hashes** (`pip install --require-hashes`). |
| `docs-site/package.json` + lockfile (new) | `likec4`, `@playwright/test`, exact versions. Separate from the root `package.json` of the connectors (§9). |
| `docs-site/build.sh` (new) | Runs the two builds and places the viewer under `site/architecture/`; used by `make docs-check` and by the Dockerfile, so both assemble the site the same way. |
| `docs-site/tests/` (new) | Browser suite and static scan of §3.10, plus the reviewed allowlist of dormant strings. |
| `docs-site/Dockerfile` (new) | Three stages of §3.6, all pinned by digest; OCI labels. **Build context: repository root** (`docker build -f docs-site/Dockerfile .`), with a `.dockerignore` keeping everything but `documentation/`, `mkdocs.yml` and `docs-site/` out of the context. |
| `docs-site/nginx.conf` (new) | `Content-Security-Policy` with `default-src 'self'` and `connect-src`, `font-src`, `frame-src` limited to `'self'`; `X-Content-Type-Options`; `try_files`; custom 404. Defence in depth for the dormant third-party URLs in the LikeC4 bundles (§10, T4). |
| `.python-version`, `.nvmrc` | The single source of the Python and Node versions for CI, local runs and the Dockerfile build stages. |
| `deploy/docs-chart/` (new) | Separate chart: Deployment, Service, Ingress, NetworkPolicy; host name, digest and exposure as required private values. Sensitive path (ADR-0015 invariant 11). |
| `Makefile` | `docs-install`, `docs-serve`, `docs-check`, `docs-image`. |
| `.github/workflows/ci.yml` | Job `docs`: `actions/setup-python` and `actions/setup-node` pinned by SHA, reading `.python-version` and `.nvmrc`; `make docs-install`; `make docs-check`. No Docker needed, no image build, no push. |
| `documentation/runbooks/deploy-docs.md` (new) | §3.6 checks and §3.7 delivery steps; no address. |
| `documentation/adr/0016-documentation-site.md` (new) + index | §4. |
| `CLAUDE.md`, `README.md`, `CHANGELOG.md` | Commands and pointer. |

### 3.10 CI: one entry point

`make docs-check` runs, in order, and fails on the first error:

1. Model validation (`likec4 validate`).
2. One build through `docs-site/build.sh`: Zensical strict (relative links and anchors) and the viewer under `/architecture/`.
3. Browser test on that build, served locally, following **the real reading journey of §8 to its end**:
   - from the context view, open the containers view, then the dynamic view "a tool call" through the interface (relationship `navigateTo` in LikeC4; in Structurizr, double-click is a **hypothesis** to confirm, otherwise an explicit link evaluated with the same criteria);
   - copy the link **from the interface** (share or copy-link control, or the address bar if the tool exposes the view in the URL), open it in a new page, and assert that the view shown is "a tool call";
   - the back button returns to the previous view, then to the previous page;
   - the same journey is run with the keyboard only and at 390 px wide;
   - every internal link of every generated page answers 200; **Zensical does not validate absolute links** (T2-Z: `/design/nope/` passed the strict build), so pages use relative links, and links to the viewer (`/architecture/#/view/<id>/`) are checked by the test: each `<id>` must be a view of the model (`likec4 export json`), and an unknown id fails;
   - the keyboard journey is the one recorded in §10 (Tab to the node, Enter to select it, Tab to "Navigate to view", Enter; Tab to the relationship's "Navigate to view", Enter);
   - network check at **browser-context level** (`context.route`), service workers blocked (`serviceWorkers: 'block'`): every request whose origin differs from the **exact origin of the served site** is counted, and the test fails if the count is not 0 ([Playwright network](https://playwright.dev/docs/network));
   - the check covers **every generated page**, not only the architecture page: a crawl loads each HTML file of the build, and the interactive paths (diagram navigation, **search** with a query that returns results) are run in the browser;
   - a static scan of every generated HTML, CSS and JS file lists absolute URLs to other origins (`src`, `href` of stylesheets and scripts, `@import`, `url()`, `@font-face`); a hit fails unless it is a plain hyperlink the reader must click, or a **dormant string listed in a reviewed allowlist** with the reason it is never fetched (T4 found the LikeC4 bundles embed CDN font URLs that are not requested at run time);
   - the browser test also listens for `securitypolicyviolation` events when run against the served image, so an attempt blocked by the CSP is still counted;
   - if access goes through an identity provider (§9), the redirect to its origin before authentication is expected and checked separately; after authentication, the count of other-origin requests must be 0.

The CI job runs only `make docs-check`; there is no separate `docs-build` step that could pass without the test.

**Same checks on the image.** CI and the Dockerfile use the same versions of **both runtimes** (`.python-version`, `.nvmrc`; the Dockerfile's build-stage tags match them, checked by a small test) and the **same lockfiles** (`docs-site/requirements.txt` with hashes, `docs-site/package-lock.json`), and both assemble the site with `docs-site/build.sh`. At each release, the runbook runs the same browser suite and static scan **against the container pulled by digest** (§3.7 step 3), so a divergence between the CI build and the image build is caught before deployment (done in T5).

## 4. ADR check

- **ADR-0006.** Exact versions and lockfile; images pinned by digest; no workflow builds or pushes. Playwright becomes a development dependency for the browser test: justified in the PR's `## Dependencies` section.
- **ADR-0007.** `docs-check` fails on invalid model, broken link or anchor, unknown view, external request.
- **ADR-0009 / ADR-0015 invariant 5.** No cluster identifier, host name or registry in this repository.
- **ADR-0010 / ADR-0012.** This dossier; the PR touches `deploy/`, `.github/workflows/` and adds a Dockerfile: committee `pr_review`.
- **ADR-0013.** Scope to be recorded in ADR-0016: proposal, the fail-closed observability gate applies to connectors, not to a static documentation server; access logs go to stdout and are collected like other pods.
- **ADR-0015.** Pending merge; this Story starts after it. Pod hardening of invariant 4 applied; namespace and release separate from the connectors'.
- New **ADR-0016**: generator, diagram tool, private exposure, no external request at view time, ADR-0013 scope.

## 5. Dependencies

Development only; the served image holds static files and a web server.

- Python, exact versions with hashes: `zensical` and its tree.
- npm, exact versions: `likec4`, `@playwright/test`.
- Images, by digest: Python (site build), Node (viewer build), unprivileged static web server (serve). No Structurizr image.
- GitHub Actions, by SHA: `actions/setup-python`, `actions/setup-node`.

## 6. Risks

| # | Risk | Mitigation |
|---|---|---|
| R1 | Zensical 0.1.x or LikeC4 monthly releases break the build. | Exact pins and hashes; upgrades are their own Story, re-running the full `docs-check` and the image checks. |
| R2 | Existing Markdown needs changes. | T2 inventory before starting. |
| R3 | A viewer loads fonts or scripts from a CDN. | T4 counts requests; vendor what is needed or drop the option. |
| R4 | Iframe embedding (I3) breaks back button or deep links. | T3; link to the viewer instead of embedding. |
| R5 | The site is reachable by unauthorised clients. | Private exposure; runbook checks on pages, assets and search index. |
| R6 | ADR-0015 changes before merge. | Story starts after the merge. |
| R7 | The deployed image differs from the tested one. | Digest recorded, verified after deploy, T5 on that digest. |

## 7. Test plan

Covered by `make docs-check` (§3.10) for every change, by T5 for the image, and by the runbook checks of §3.6 and §3.7 for the deployment. Negative checks run once on a scratch branch, each must fail `docs-check`: broken link, broken anchor, invalid model, unknown view id, a page that adds an external script.

## 8. Success criteria

**Reading scenario (two minutes, acceptance criterion).** Starting from the context view, a reader:

1. identifies the factory's boundary and its external dependencies (Claude, vendor API, observability chain);
2. opens the containers view;
3. understands the direction and purpose of one flow, by opening the dynamic view "a tool call";
4. copies, from the interface, a link to the view reached at the end ("a tool call") that, opened in a new tab, shows that exact view; the back button then returns to the previous view.

A reader who does not know the factory runs the journey without help during the trials; the automated test proves the links work, this reader says whether boundaries and flows are understandable. Their remarks go in §10.

The same scenario passes with the keyboard only and on a 390 px-wide screen. Each view has a title, a scope, a legend and labelled arrows.

**Guarantees.**

- `make docs-check` is green in CI and counts zero requests to another origin, over every generated page and the search.
- The deployed pod runs the recorded digest, built from the recorded commit.
- Unauthorised access is refused for pages, assets and search index; egress is denied, proven from a debug container.
- No cluster identifier appears in the repository; ADR-0016 accepted.

## 9. Questions for the owner

1. ~~Generator~~ **Agreed 2026-12-14 by the owner in review of R4.2: Zensical + I2.**
2. **Exposure:** private network only, or behind the identity provider? (Public not recommended.)
3. **Third view:** keep the dynamic view "a tool call" in the first delivery?
4. **Ordering:** separate `docs-site/package.json`, or wait for the bootstrap Story's root `package.json`?
5. **ADR-0013 scope:** accept that the fail-closed gate does not apply to a static docs server?
6. **Reader test:** who plays the reader without context?
7. ~~Site scope~~ **Decided 2026-12-13 by the owner: `documentation/templates/` and `documentation/reviews/` are excluded.** They are not generated at all (not merely hidden from the navigation) and are absent from the search index; they remain readable on GitHub.

## 10. Trial results

Run on 2026-12-13 in a cloud container (Node 22.23.5, Docker 29.9.3, Chromium via Playwright, Python 3.13), on a copy of `documentation/` from `main`, outside the repository. Interception at browser-context level, service workers blocked, requests compared with the exact origin of the served site. **All trials done except the reader without context.**

| # | Subject | Result | Evidence |
|---|---|---|---|
| T1 | LikeC4 model | **Pass.** Three views valid (`likec4` 1.61.1). The relationship Claude → Ingress carries `navigateTo toolCall`; every edge has an accessible label with its technology and "Opens view toolCall". | `validate` output |
| T1 | Structurizr model | **Pass.** Same views; `validate` exit 0; `export -format static` runs in the **plain image with `--network none`** (no Playwright), 2.4 MB. The intro dialog is disabled by a **workspace-level** property (a views-level property is ignored). One-line style blocks are rejected by the DSL. | `structurizr/structurizr:2026.09.19@sha256:7211…` |
| T2 | Starlight over the decided scope | **Pass with three adaptations, no page rewritten.** 24 sources → 24 routes + 404; nothing from `templates/` or `reviews/`. Adaptations: titles from H1 (custom loader; Astro 7 needs `@astrojs/markdown-remark` to run remark plugins, used to drop the duplicate H1); `.md` links rewritten to routes (**the validator's defaults let the 14 broken `.md` links of `adr/index.md` pass silently**; `errorOnRelativeLinks: true` exposes them); symlink `src/content/docs → documentation/` because the validator resolves pages there. With strict settings a broken page link and a broken anchor fail the build. No home page. | `astro` 7.5.1, Starlight 0.43.3, validator 0.27.2 |
| T2-Z2 | Zensical + viewer path (R4.3) | `exclude_docs: architecture/` with `factory.c4` inside `documentation/architecture/`: build strict OK, **no `.c4` in the output, no generated `/architecture/`**, search index without architecture entries; the new `index.md` gives `/`. **Absolute links are not validated** (a link to `/design/nope/` passes): covered by the browser test (§3.10). | |
| T2-Z | Zensical over the same scope | **Pass with zero adaptations.** 24 pages; titles from H1, one H1 per page; `.md` links resolved (`./0001-…/`); `strict` + `validation` make a broken page link and a broken anchor fail (exit 1); `exclude_docs` removes the two folders; `theme.font: false`; 25 pages crawled, **0 external requests**, static scan 0 hits. No home page either. Search not exercised (selector not found in the trial). | `zensical` 0.1.6 |
| T3-I1 | LikeC4 embedded | **Without wrapper: fail.** Clicking opens an overlay; navigation inside it **does not change the URL**; Back leaves the page. **With a ~30-line wrapper on the public API** (`ReactLikeC4`, `onNavigateTo`, URL hash): context → containers → tool call; URL `#view=toolCall` reopens that view in a new tab; Back returns to containers, then context. Navigation buttons are `inert` until hover but reachable by Tab. Dynamic view labels hard to read in the content column. | `@astrojs/react` 7.1.10, React 19.3.1 |
| T3-I2 | LikeC4 static viewer | **Pass natively with `--use-hash-history`.** Context → containers → tool call; URL `#/view/toolCall/` opens it in a new tab; Back steps through the views; Share control present; Tab reaches "Navigate to view"; legible at 390 px. Without the flag, deep links 404 on a static server (history routes). | `likec4 build` |
| T3-I2-kb | LikeC4 viewer, keyboard only (R4.3) | **Pass, no mouse.** Tab to the "MCP factory" node, **Enter selects it** (its "Navigate to view" button is `inert` until the node is selected or hovered), Tab, Enter → `#/view/containers/`; Tab to "Relationship from Claude to Ingress", then its "Navigate to view", Enter → `#/view/toolCall/`; that URL opened in a new page shows "A tool call"; Back → containers → context; 0 external requests. The Share dialog offers embed snippets, not a page link, so the link to copy is the address bar (the view is in it); its script snippet points to the site root instead of `/architecture/` (cosmetic, not used). Browser keyboard shortcuts for Back cannot be driven headless; Back is exercised through the history API. | `kb5.js` |
| T3-I3 | Structurizr static | **Partial.** Standalone: views in the hash (`#Containers`, `#ToolCall`); a copied link reopens the view; Back works. Navigation by arrow keys and Space quick navigation; **double-click to "zoom in" not reproduced under automation**; no link from a relationship to the dynamic view; **no Tab-focusable diagram control**. Embedded by iframe: navigation changes the iframe's URL only; Back works through joint history, but **the top-level address does not carry the view**. Unreadable at 390 px with `autoLayout lr`. | screenshots |
| T4 | Whole site, runtime | **0 requests to another origin** over every generated page (30), the three viewers and a search returning 17 results (none from excluded folders). The I1 CDN font request disappears with `injectFontCss={false}`. | request log |
| T4 | Whole site, static scan | **18 hits**: CDN font URLs (`cdn.jsdelivr.net/fontsource/...@latest`) embedded in the LikeC4 bundles of I1 and **I2**, never requested at run time in the trials. Hence the allowlist and CSP of §3.9–§3.10. | scan output |
| T4 | Pagefind and 404 | The 404 page has no `data-pagefind-body`, so Pagefind scans it but **does not index it**: index page count 25 = 24 docs + architecture. No `data-pagefind-ignore` needed; the test asserts it. | `pagefind-entry.json` |
| T5 | Image | Built from a root context with the pinned Node and `nginx-unprivileged` stages; pushed to a local registry; **the published digest names an OCI index** (one `linux/amd64` manifest + one attestation manifest), so §3.7 step 5's index-vs-platform check is needed. Local tags removed, image **pulled by digest** and run `--read-only`, `--cap-drop ALL`, `no-new-privileges`, user 101, `/tmp` tmpfs; CSP header served; **I1 and I2 journeys and the T4 crawl re-run against the container: same results.** Sandbox-only: the build stage received the sandbox's proxy CA through a BuildKit secret, not present in the real Dockerfile. | index `sha256:7c07…`, platform `sha256:cfab…` |
| — | Reader without context | Not run: the owner designates a reader. | |

**Engine decision after trials**: **I2** (LikeC4 static viewer) with **Zensical** as generator, agreed by the owner on 2026-12-14. I1 is not retained: it works only with our wrapper and couples the diagrams to Astro. I3 is not retained for exploration quality; Structurizr DSL remains available if strict C4 semantics become a requirement.

---

## Verdict

**Verdict**: `PASSED | REJECTED` · **Date**: YYYY-MM-DD · **Committee session**: `<8 hex>` · **Meeting**: `meeting#<n>`

**Blockers**:

**Owner decision**: <accepted / waiver with reasons>
