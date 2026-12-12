# ADR-0011 — OpenProject is the orchestrator; this repository holds identifiers only

**Status**: `active`
**Date**: 2026-12-12
**Introduced by**: initial project setup

---

## Context

The owner runs all his projects from one self-hosted OpenProject instance: Stories, versions, gates and review meetings live there. This repository is public. The instance address, its API key and the tooling that drives it must not become reachable or discoverable through a public repository, its pull requests, its issues or its CI.

## Decision

OpenProject is the single source of truth for Stories, their state and their versions. This repository refers to OpenProject only through identifiers: the Story id (`CVN-N<nnn>-E<letters>-S<nn>`) and the work package number (`wp#<n>`). The tooling that talks to OpenProject lives in the owner's private governance repository and runs on the owner's machine; this repository calls it through Make targets that read its location from a git-ignored local file. No OpenProject credential or address is stored in this repository or in its GitHub settings.

## Invariants

- **Invariant 1**: No OpenProject address, link or screenshot appears in any committed file, commit message, pull request, issue or comment of this repository.
- **Invariant 2**: This repository has no GitHub Actions secret and no workflow that contacts OpenProject.
- **Invariant 3**: No Story work starts without a Story in the active OpenProject version whose state allows it; state changes are made only through the governance tooling, each with a verdict and evidence.
- **Invariant 4**: The OpenProject credential is read by the governance tooling from its own private location; it is never copied into this working tree, never exported in the shell used by the coding agent, and never printed.
- **Invariant 5**: Tool output pasted into a pull request or issue is checked for addresses first; the local `forbidden-strings` pre-commit hook is installed on every clone that has access to the governance tooling.
- **Invariant 6**: A GitHub issue exists for each Story and carries its Story id in the title; the link from OpenProject to GitHub is stored in OpenProject, never the reverse.

## Alternatives rejected

- **Copy the OpenProject scripts into this repository and store the key as an Actions secret**: puts an OpenProject credential within reach of every workflow of a public repository and publishes private tooling.
- **GitHub Issues as the tracker for this project**: splits the owner's portfolio across two orchestrators and loses versions, gates and meetings.
- **Publish the instance address and rely on its login page**: the address is weak as a secret but there is no benefit in advertising it.

## Consequences

- **Positive**: One orchestrator for all projects; nothing in the public repository can reach it.
- **Negative**: State changes need the owner's machine; there is no automatic synchronisation from CI.
- **Neutral**: Contributors without access to the governance tooling can still open issues and pull requests; the owner maps them to Stories.

## Rollback

Move tracking to GitHub Issues through a superseding ADR; no secret needs rotating because none is stored here.

## References

- Design: `documentation/connectors/zotero/design.md`
- Index: `documentation/adr/index.md`
- Process: `documentation/process/GOVERNANCE_TOOLING.md`
