# ADR-0009 — Public repository hygiene

**Status**: `active`
**Date**: 2026-12-12
**Introduced by**: initial project setup

---

## Context

The repository is public. Anything committed is permanent in forks and caches even after deletion.

## Decision

No secret, real hostname, tailnet name, Zotero user ID, token or personal identifier is ever committed, in code, tests, documentation, examples, logs or commit messages. Local configuration lives in git-ignored files. Secret scanning runs before each commit and in CI.

## Invariants

- **Invariant 1**: `.env`, `serve.json` and any file under `secrets/` are git-ignored; only `.env.example` with obviously fake values is committed.
- **Invariant 2**: The pre-commit configuration includes secret detection with a committed baseline, and private-key detection.
- **Invariant 3**: Examples use reserved names such as `example.invalid`.
- **Invariant 4**: Test fixtures are synthetic; no export of a real library is committed.

## Alternatives rejected

- **Private repository**: the owner chose a public one; hygiene is required either way.
- **Rely on review alone**: a single missed commit is irreversible.

## Consequences

- **Positive**: The project can be shared and reviewed openly.
- **Negative**: Deployment-specific files must be created by hand on the target machine.
- **Neutral**: Screenshots and logs need checking before being posted in issues.

## Rollback

If a secret is committed: rotate it immediately, then rewrite history; rotation is the control, not the rewrite.

## References

- Design: `documentation/connectors/zotero/design.md`
- Index: `documentation/adr/index.md`
