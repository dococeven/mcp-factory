# Seed for the first Epic — Zotero connector

To be created in OpenProject by the owner, who assigns the Need, Epic and Story ids. Once created, this file is replaced by the Epic document built from `documentation/templates/TEMPLATE_epic.md`.

## Goal

Deliver the first connector, and with it the factory: Claude reads the owner's Zotero library through a server built from `core/` and `connectors/zotero/`, running on the owner's cluster in an isolated namespace, authenticated and observed.

## Exit gate

From Claude, each lot 1 tool of `documentation/connectors/zotero/design.md` returns a correct result on the real library; an unauthenticated request is refused; every call is visible in Grafana with the deployed build SHA; all contract tests pass.

## Stories, in order

1. Repository bootstrap: workspace, toolchain, npm scripts behind the Makefile targets, CI green on an empty project.
2. GitHub settings, CodeRabbit, local governance wiring, `make obs-check` passing.
3. Core, part 1: configuration, observability with its gates, authentication, MCP endpoint, loading a dummy connector with one `ping` tool; contract tests.
4. Feasibility on the cluster with the dummy connector: isolated namespace, chart, ingress, connector added in Claude, observability evidence, runbook validated.
5. Core, part 2: upstream HTTP client (allowed hosts, queue, back-off, error mapping) and fake upstream server.
6. Zotero client and `zotero_status`.
7. Zotero read tools, one Story per tool or small group, as listed in the design doc.
8. Zotero deployment, dashboard, post-deploy smoke; connector template extracted to `templates/connector/` from what Zotero needed.

## Not in this Epic

Write tools for Zotero; any second connector.
