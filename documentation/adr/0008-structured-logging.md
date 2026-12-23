# ADR-0008 — Structured logging without secrets or library content

**Status**: `active`
**Date**: 2026-12-12
**Introduced by**: initial project setup

---

## Context

Logs are the only way to understand what a connector did in production, and they must be safe to paste into a public issue.

## Decision

All logging goes through one `logEvent(name, fields)` helper. It emits each event as an OpenTelemetry log record exported over OTLP (ADR-0013) and mirrors it on stdout as one line in the form `event=<name> key=value ...`. `console.*` is not used in `core/` or `connectors/`. Outcome and error code are separate fields. Secrets and library content are never logged.

## Invariants

- **Invariant 1**: No `console.log`, `console.error` or equivalent in `core/` or `connectors/` outside the logging helper (enforced by lint).
- **Invariant 2**: Every tool call emits `event=tool_called` and `event=tool_completed` with `tool`, `duration_ms`, `outcome` and, on failure, `code`.
- **Invariant 3**: No log line contains an API key, a bearer token, an `Authorization` or vendor credential headers, a query string typed by the user, or item content at the default level.
- **Invariant 4**: Start-up emits `event=server_started` with version, auth mode and whether the upstream credential is read-only.

## Alternatives rejected

- **Free-form log messages**: not searchable and prone to leaking values.
- **A general-purpose logging library**: redundant with the OpenTelemetry API required by ADR-0013.

## Consequences

- **Positive**: Logs are greppable and safe to share.
- **Negative**: Debugging content issues requires reproducing with the fake API rather than reading logs.
- **Neutral**: Slightly more ceremony per log call.

## Rollback

Not applicable.

## References

- Design: `documentation/connectors/zotero/design.md`
- Index: `documentation/adr/index.md`
