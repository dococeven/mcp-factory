# ADR-0000 — All code is written in Python

**Status**: `active`
**Date**: 2026-12-24
**Introduced by**: owner decision, 2026-12-24

---

## Context

The owner's founding rule is that all code is written in Python. The rule was not written in this repository: the bootstrap set up a TypeScript toolchain, and no ADR recorded a choice of language. The first version of `core/` was then written in TypeScript (`CVN-N016-EA-S03`, PR #26, not merged).

The MCP project and OpenTelemetry both publish official Python packages, so the other ADRs can be met in Python.

## Decision

All code of the factory is written in Python: `core/`, `connectors/`, `templates/connector/`, their tests and the project's tooling. The TypeScript toolchain and code are removed, not kept alongside.

Shell stays allowed for the short scripts in `scripts/` and for CI steps. Declarative files (YAML, Helm, Makefile, Dockerfile) are not concerned.

## Invariants

No new TypeScript or JavaScript is written from the date of this ADR. Invariants 1 to 4 are binding from the merge of `CVN-N016-EA-S01`, reopened to replace the toolchain that is still on `main`.

- **Invariant 1**: The repository contains no TypeScript or JavaScript source file.
- **Invariant 2**: The repository contains no `package.json`, no npm lockfile and no Node.js version file.
- **Invariant 3**: The Python version is pinned in one file, and local runs, CI and the container image use it.
- **Invariant 4**: The rules of ADR-0006 apply to Python packages: exact versions, a committed lockfile, and an installation that fails when the lockfile is out of sync.

## Alternatives rejected

- **Keep TypeScript**: contrary to the owner's founding rule.
- **Python for connectors, TypeScript for `core/`**: two toolchains, two dependency trees to audit, and a process boundary between a connector and its core.

## Consequences

- **Positive**: One language for the code and the existing governance scripts.
- **Negative**: The bootstrap toolchain and the first version of `core/` must be redone and reviewed again.
- **Neutral**: The design is unchanged: architecture, authentication, observability gate, isolation and process.

## Rollback

A superseding ADR that names the new language and the migration plan.

## References

- Related ADRs: 0002 (names `fetch`), 0006 (names `npm ci` and `package.json`), 0008 (names `console.log`), 0013, 0014. Their npm and TypeScript wording is adapted by `CVN-N016-EA-S01`.
- PRs: #26
