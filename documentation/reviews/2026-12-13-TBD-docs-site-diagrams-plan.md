# Plan — `<story id: to be created>` — Documentation server on the cluster with architecture diagrams

**Story**: `<to be created by the owner>` · **wp**: `wp#<n>` · **Issue**: #<n> · **Date**: 2026-12-13 · **Revision**: 4.1

> Draft written before the Story exists. The owner creates the Story (`make op-create-story`) and renames this file to `2026-12-13-<cvn_id>-docs-site-diagrams-plan.md` before the committee review.
>
> **Revision history.**
> R1: local site, Zensical + Structurizr → Mermaid.
> R2: owner review: SVG and VitePress variants, blocking drift check, offline test, scope and migration cost.
> R3: site served from the owner's cluster (ADR-0015, pending merge); best-in-class diagrams; wider search. R3.1: TeX/TikZ → SVG added.
> R4: owner review of R3.1. R3 wrongly stated that Structurizr's interactivity needs its paid server; the free `export -format static` produces an interactive viewer. Corrected, and Structurizr is back in the comparison. Three integrations are now tested on the same views with the same reading scenario; the reading scenario becomes an acceptance criterion; CI, cluster and delivery gaps closed; §10 added.
> R4.1: owner review of R4 (verdict: run the trials, reserve deployment approval). The tested journey now goes to the dynamic view with a link copied from the interface; the delivered artefact's digest is verified per release, including OCI index vs platform manifest; the no-external-request check covers the whole generated site; the site scope is decided before T2.

## 1. Goal and scope

**Goal.** Serve `documentation/` as a documentation site hosted on the owner's cluster, built from a tagged commit, in which a reader **understands** the factory's architecture, **explores** it, and can rely on the deployed site to keep its guarantees (private exposure, no external request, the image that was tested is the image that runs).

**In scope (first delivery)**

- A site generator over the existing `documentation/` folder. Existing pages stay plain Markdown, in place; only the new architecture page may use MDX.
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
| **Structurizr** | `structurizr/structurizr:2026.09.19` | **Free** `export -format static` produces a static, interactive diagram viewer: double-click navigation between views, zoom, diagram key, tooltips, perspectives, animation, element descriptions and metadata. Documentation and decisions are stripped. Embedding by `<iframe src="index.html?diagram=<key>">` plus `js/structurizr-embed.js`; deep links by the `diagram` query parameter; the intro modal is turned off with `structurizr.introduction=false` ([static site](https://docs.structurizr.com/export/static-site), [commands](https://docs.structurizr.com/commands)). Only `server` is licensed ([binaries](https://docs.structurizr.com/binaries)). Not documented: external resources loaded by the viewer, whether static export needs Playwright, input/output flags (trial). |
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

| | **I1 — Starlight + LikeC4 embedded** | **I2 — Starlight + LikeC4 static viewer under `/architecture/`** | **I3 — Starlight + Structurizr static export** |
|---|---|---|---|
| How | Vite plugin; one MDX page `architecture.mdx` with a client-hydrated `LikeC4View` per view | `likec4 build` output copied into the image under `/architecture/`; docs pages link to it | `export -format static` output under `/architecture/`; embedded by iframe in the architecture page, or linked |
| Strength | Navigate the diagram in the middle of a documentation page | Same model as I1, no React in the docs build, Markdown untouched | Strict C4 semantics, mature viewer |
| Cost | React and the LikeC4 runtime in the docs build; MDX for that one page | Reader moves to a dedicated interface | Iframe: back button, deep links and sizing to verify; manual layout requires JSON |
| What the trial decides | Does the real integration keep the interactions (click-through, relationship to dynamic view, deep link)? | Is the hand-off between docs and viewer acceptable? | Navigation in the page, back button, offline rendering |

Starlight is the generator for all three, so the trial compares diagram integrations, not generators. If Starlight fails T2, Zensical replaces it with the same three integrations (web component or iframe), at the migration cost stated in §3.8.

### 3.3 Recommendation (conditional)

Submit to the committee: **I1** if the reading scenario (§8) and corpus compatibility (T2) are demonstrated; **I2** as fallback; **I3** tested before the engine choice is closed. The trial results go in §10 before the committee session.

### 3.4 Decisions that remove ambiguities

- **"Follow a relationship".** The first delivery includes a third view: a dynamic view "a tool call" (Claude → ingress → connector → vendor API, and the connector → collector event), reached from the relationship Claude → connector via `navigateTo` in LikeC4, and from the containers view by double-click in Structurizr. A relationship's own details (description, technology) are also shown where the tool allows. If the owner prefers two views, this item and its scenario step are removed.
- **"Markdown in place".** Existing pages stay `.md`, unchanged except for fixes the link check demands. Only the new architecture page uses MDX (I1). T2 produces the inventory of every page, link, anchor and attachment that needs a change; the Story does not start if that inventory implies a rewrite.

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
- **Image.** Multi-stage build: pinned Node image to build; pinned unprivileged static web server to serve, non-privileged port, read-only root filesystem, `emptyDir` for temporary files. OCI labels carry the commit SHA (`org.opencontainers.image.revision`) and the tag. Optional provenance attestation at build time ([Docker provenance](https://docs.docker.com/build/metadata/attestations/slsa-provenance/)).
- **Cluster checks in the runbook (owner).**
  - Authorised access works; access from an unauthorised source is refused for the HTML pages, **the static assets and the search index** (Starlight's Pagefind files), not only the home page.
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

### 3.9 Files (I1; I2 and I3 differ only where noted)

| File | Change |
|---|---|
| `documentation/architecture/*.c4` (or `workspace.dsl` for I3) | Model and three views; generic names only. |
| `docs-site/` | Astro + Starlight project reading `../documentation`; `starlight-links-validator`; LikeC4 Vite plugin and `architecture.mdx` (I1), or a copy step of the viewer into `/architecture/` (I2, I3). No external fonts, analytics or scripts. |
| `docs-site/package.json` + lockfile | Exact versions (ADR-0006), or the root `package.json` once the bootstrap Story exists (§9). |
| `docs-site/tests/` | Playwright test of §3.10, run on the built output. |
| `docs-site/Dockerfile` | Build and serve stages, both pinned by digest; OCI labels. |
| `deploy/docs-chart/` | Separate chart: Deployment, Service, Ingress, NetworkPolicy; host name, digest and exposure as required private values. Sensitive path (ADR-0015 invariant 11). |
| `Makefile` | `docs-install`, `docs-serve`, `docs-check`, `docs-image`. |
| `.github/workflows/ci.yml` | Job `docs`: `make docs-install`, `make docs-check`. No image build, no push. |
| `documentation/runbooks/deploy-docs.md` | §3.6 checks and §3.7 delivery steps; no address. |
| `documentation/adr/0016-documentation-site.md` + index | §4. |
| `CLAUDE.md`, `README.md`, `CHANGELOG.md` | Commands and pointer. |

### 3.10 CI: one entry point

`make docs-check` runs, in order, and fails on the first error:

1. Model validation (`likec4 validate`, or Structurizr `validate` for I3).
2. One site build (strict links and anchors).
3. Browser test on that build, served locally, following **the real reading journey of §8 to its end**:
   - from the context view, open the containers view, then the dynamic view "a tool call" through the interface (relationship `navigateTo` in LikeC4; in Structurizr, double-click is a **hypothesis** to confirm, otherwise an explicit link evaluated with the same criteria);
   - copy the link **from the interface** (share or copy-link control, or the address bar if the tool exposes the view in the URL), open it in a new page, and assert that the view shown is "a tool call";
   - the back button returns to the previous view, then to the previous page;
   - the same journey is run with the keyboard only and at 390 px wide;
   - a page referencing an unknown view id fails (at build for I1; by the test for I2 and I3);
   - network check at **browser-context level** (`context.route`), service workers blocked (`serviceWorkers: 'block'`): every request whose origin differs from the **exact origin of the served site** is counted, and the test fails if the count is not 0 ([Playwright network](https://playwright.dev/docs/network));
   - the check covers **every generated page**, not only the architecture page: a crawl loads each HTML file of the build, and the interactive paths (diagram navigation, **search** with a query that returns results) are run in the browser;
   - a static scan of every generated HTML, CSS and JS file lists absolute URLs to other origins (`src`, `href` of stylesheets and scripts, `@import`, `url()`, `@font-face`); any hit fails unless it is a plain hyperlink the reader must click;
   - if access goes through an identity provider (§9), the redirect to its origin before authentication is expected and checked separately; after authentication, the count of other-origin requests must be 0.

The CI job runs only `make docs-check`; there is no separate `docs-build` step that could pass without the test.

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

- npm, exact versions: `astro`, `@astrojs/starlight`, `starlight-links-validator`, `likec4` (I1, I2), React if required by I1, `@playwright/test`.
- Images: Node (build), unprivileged static web server (serve), `structurizr/structurizr` (I3 export only), all by digest.

## 6. Risks

| # | Risk | Mitigation |
|---|---|---|
| R1 | Starlight 0.x or LikeC4 monthly releases break the build. | Exact pins; upgrades are their own Story. |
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

1. **Exposure:** private network only, or behind the identity provider? (Public not recommended.)
2. **Third view:** keep the dynamic view "a tool call" in the first delivery?
3. **Ordering:** separate `docs-site/package.json`, or wait for the bootstrap Story's root `package.json`?
4. **ADR-0013 scope:** accept that the fail-closed gate does not apply to a static docs server?
5. Run trials T1–T5 now?
6. ~~Site scope~~ **Decided 2026-12-13 by the owner: `documentation/templates/` and `documentation/reviews/` are excluded.** They are not generated at all (not merely hidden from the navigation) and are absent from the search index; they remain readable on GitHub.

## 10. Trial results

Run on 2026-12-13 in a cloud container (Node 22.23.5, Docker 29.9.3, Chromium via Playwright), on a copy of `documentation/` from `main`, outside the repository. Status: **T1 and T2 done; T3 and T4 in progress; T5 not started.**

| # | Integration | Result | Versions | Evidence |
|---|---|---|---|---|
| T1 | LikeC4 model | **Pass.** Three views (context, containers, dynamic "A tool call"); `likec4 validate` valid; the relationship Claude → Ingress carries `navigateTo toolCall`, exposed to assistive technology as "Opens view toolCall"; every edge has an accessible label with its technology. | `likec4` 1.61.1 | `validate` output; edge `aria-label`s |
| T1 | Structurizr model | **Pass.** Same three views in DSL; `validate` exit 0; `export -format static` runs in the **plain image with `--network none`** (no Playwright needed), 2.4 MB output; no absolute external URL in the generated files. One DSL error found on the way: one-line `element { ... }` style blocks are rejected. | `structurizr/structurizr:2026.09.19@sha256:721136283c2f9cf1ba69037bc9de136c579d66fdcb2d771cb60546ec68def1a5` | export log |
| T2 | Starlight over the decided scope | **Pass with three adaptations, no page rewritten.** 24 source files retained (scope: `templates/` and `reviews/` excluded) → 24 routes + 404; nothing generated from the excluded folders; Pagefind indexed 25 HTML files (24 pages + 404). | `astro` 7.5.1, `@astrojs/starlight` 0.43.3, `starlight-links-validator` 0.27.2, `@astrojs/markdown-remark` 7.4.0 | build log, route list |
| T2 | adaptation 1: titles | Existing pages have no frontmatter `title`, which Starlight requires. A 25-line custom content loader takes the title from the first H1, in place. A remark plugin removes the duplicated H1; Astro 7's default Markdown processor no longer runs remark plugins, so `@astrojs/markdown-remark` must be added. | | |
| T2 | adaptation 2: links | The 14 links in `adr/index.md` use the GitHub form `0001-....md`. **With the validator's defaults they pass silently and are broken in the site** (`href="0001-....md"` → 404), because relative links are not checked unless `errorOnRelativeLinks: true`. A remark plugin rewrites `.md` links to site routes; with strict validation all links then pass, and a deliberately broken page link and a broken anchor both fail the build (exit 1). | | negative test |
| T2 | adaptation 3: location | The link validator resolves pages relative to `src/content/docs`; loading `documentation/` from another path made valid links fail. A symlink `src/content/docs → documentation/` fixes it without moving files. | | |
| T2 | other inventory | No home page (`/` is 404): one new `documentation/index.md` needed. File names in upper case (`process/STORY_WORKFLOW.md`) become lower-case routes. 47 path mentions in backticks are text, not links, unchanged. | | |
| T3 | I1 Starlight + LikeC4 embedded | **In progress.** The three views render in the MDX page. Clicking a diagram opens LikeC4's overlay browser (navigate to view, relationship browser, element details), but **the page URL does not change while navigating in the overlay**: no shareable link to the view reached, to be confirmed. | `@astrojs/react` 7.1.10, `react` 19.3.1 | screenshots |
| T3 | I2 LikeC4 static viewer | In progress. Gallery of the three views at `/architecture-viewer/`; project name shows "default" (configurable). | | |
| T3 | I3 Structurizr static | In progress. Views addressed by URL hash (`#SystemContext`); the intro dialog still appears (property placement to fix). | | |
| T4 | external requests | **Partial, finding:** with interception at context level and service workers blocked, **I1 makes 1 external request**: the IBM Plex Sans font from `cdn.jsdelivr.net` (`fontsource/.../ibm-plex-sans:vf@latest/...`), an **unpinned** third-party font loaded by the LikeC4 React component. I2 landing page, I3 landing page and a regular docs page: 0. Crawl of every page and search still to run. | | request log |
| T5 | image by digest | Not started. | | |
| — | reader without context | Not started (owner to designate a reader). | | |

**Engine decision after trials**: pending T3–T5.

---

## Verdict

**Verdict**: `PASSED | REJECTED` · **Date**: YYYY-MM-DD · **Committee session**: `<8 hex>` · **Meeting**: `meeting#<n>`

**Blockers**:

**Owner decision**: <accepted / waiver with reasons>
