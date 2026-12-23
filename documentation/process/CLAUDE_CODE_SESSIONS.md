# First sessions with Claude Code

Prompts to paste into Claude Code, one Story at a time. Use plan mode so that nothing is written before you approve. Each prompt assumes the process in `CLAUDE.md`: Story picked, issue open, plan dossier reviewed before any code.

## Before the first session (owner)

1. Create the project, the first Epic and its Stories in OpenProject from `documentation/epics/zotero-epic-seed.md`.
2. Apply `documentation/process/GITHUB_SETUP.md` and the local setup of `documentation/process/GOVERNANCE_TOOLING.md`.
3. Check `make obs-check` passes. Nothing else runs until it does.

## Session 0 — bootstrap Story

```
Read CLAUDE.md, documentation/adr/index.md and every ADR, documentation/process/STORY_WORKFLOW.md
and documentation/process/GOVERNANCE_TOOLING.md. Do not write code.

Also read documentation/design/factory.md and documentation/connectors/zotero/design.md.

We start Story <cvn_id> (wp#<n>, issue #<n>): repository bootstrap of the factory. Write the plan dossier:
Node.js LTS version and the minimal dev toolchain (checked in the official docs, with links and
exact versions), the npm scripts behind each Makefile target, the .nvmrc and devcontainer image tag.
No runtime dependency: the MCP SDK and OpenTelemetry versions are chosen by the Story that installs them. Then stop: the dossier goes to the
committee before any implementation.
```

The prompts below predate the Story process: use each as the content of a Story, not as a way around the process.

## Milestone 0 — verify and plan

```
Read CLAUDE.md and everything in documentation/. Do not write code yet.

1. Open the current official documentation listed under "References" in documentation/connectors/zotero/design.md:
   the MCP TypeScript SDK, Claude's "Build an MCP server" and "Authentication for
   connectors" pages, and the Zotero Web API pages.
2. Tell me which MCP SDK version and which Node.js version you propose to target,
   and what the minimal set of dependencies is.
3. List every statement in documentation/connectors/zotero/design.md that the documentation contradicts or does
   not confirm, with the link.
4. Propose the repository layout and the plan for milestone 1.

Then stop and wait for my answers to the open decisions in section 9 of the spec.
```

## Milestone 1 — skeleton

```
Implement milestone 1 from documentation/connectors/zotero/design.md: project setup, the zotero_status tool only,
token authentication, tests against a mocked Zotero API, and a CI workflow that only
lints, type-checks and tests. Follow the ground rules in CLAUDE.md. Show me the plan
first.
```

## Milestone 2 — lot 1 tools

```
Implement milestone 2: the Zotero client with its request queue and back-off, then the
remaining lot 1 tools from section 6 of documentation/connectors/zotero/design.md, one commit per tool, each with
tests. Stop after each tool if anything in the Zotero documentation differs from the
spec.
```

## Milestones 3 and 4 — container and cluster

```
Implement milestone 3, then help me through milestone 4 step by step. Treat
documentation/runbooks/deploy-cluster.md as an unverified draft: check each setting against current
Kubernetes and Helm documentation, and correct the file as we learn. I will run the
commands on the cluster myself and paste the output. Never ask me to paste a secret, and
never write the cluster's names or addresses in the repository.
```

## Before each commit

```
Check the diff for secrets, hostnames and personal identifiers, run the tests, and
update the docs and CHANGELOG.md.
```
