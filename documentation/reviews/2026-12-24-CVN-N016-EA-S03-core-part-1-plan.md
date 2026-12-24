# Plan — CVN-N016-EA-S03 — Core part 1: configuration, observability gates, authentication, MCP endpoint, dummy connector, contract tests

**Story**: `CVN-N016-EA-S03` · **wp**: `wp#279` · **Issue**: #5 · **Date**: 2026-12-24

**Revision 2.** Answers the manual review `1fc0e52a` of revision 1 (REJECTED): start-up confirmation tied to `server_started` (B1, section 3.3), gate checked again just before tool code (B2, section 3.5), and its recommendations M1 to M5. Decisions D1 to D4 are settled (section 9).

## 1. Goal and scope

mcp-factory produces self-hosted remote MCP servers ("connectors") that Claude calls over HTTPS. All connectors share `core/`; each one runs as its own process and container on the owner's cluster, behind an ingress. The repository has a toolchain (Node 26.15.1 running TypeScript directly, TypeScript 7.1.2, oxlint, Vitest) and no server code yet.

**Delivers**: the first running server. It loads one connector, refuses to start on bad configuration or without a working observability export, authenticates every request to `/mcp`, stops serving tools when the export has been failing too long, and serves a `dummy` connector with one tool, `dummy_ping`. A contract test suite runs against every registered connector.

**Out of scope**:

| Not here | Where |
|---|---|
| Container, Helm chart, ingress, adding the connector in Claude | S04 |
| Upstream HTTP client, fake upstream; contract tests on upstream hosts, `DELETE` and result truncation | S05 |
| Any Zotero code | S06 and later |
| `oauth` authentication mode | a Story of its own, if a need appears (D1) |
| Local collector, Loki and Grafana (`make obs-up`) | a later Story (D4, section 3.8) |

## 2. Verified facts

Checked on 2026-12-24. "Measured" means run on Node 26.15.1 with the exact versions of section 5, in a throwaway folder, against local servers only.

### Confirmed in documentation

| Fact | Source |
|---|---|
| Latest MCP revision is `2026-07-28`: no session, no GET stream, no `initialize`. Servers must validate `Origin` and answer 403 when it is present and invalid | [transport](https://modelcontextprotocol.io/specification/2026-07-28/basic/transports/streamable-http.md) |
| SDK v2 serves that revision and, statelessly by default, the revisions from `2024-10-07` to `2025-11-25`, from one handler: `createMcpHandler(factory)`, mounted on `node:http` with `toNodeHandler` | [serving](https://ts.sdk.modelcontextprotocol.io/v2/serving/http.html), [versions](https://ts.sdk.modelcontextprotocol.io/v2/protocol-versions.html) |
| That handler checks no `Host`, no `Origin` and no token: the caller must do it in front | same serving page |
| Claude can send a fixed `Authorization` header to a custom connector on every plan (Free to Enterprise). The value is sent exactly as typed, so it must include `Bearer ` | [add a connector](https://claude.com/docs/connectors/custom/add-unlisted), [authentication](https://claude.com/docs/connectors/building/authentication.md) |
| Tool names have at most 64 characters; read-only tools declare `title` and `readOnlyHint: true` | [review criteria](https://claude.com/docs/connectors/building/review-criteria.md) |

The Zotero design (12 December) described request headers as a beta limited to some organizations. The current page no longer says so.

### Measured

| # | Observation | Consequence in the design |
|---|---|---|
| M1 | `LoggerProvider.forceFlush()` **resolves even when the export failed** (401, 503, timeout, connection refused) | A start-up gate based on it would always pass. The gate reads the result of each export (3.3) |
| M2 | A collector that answers 200 with `partialSuccess.rejectedLogRecords: 1` is reported as a **success**; the only trace is a warning on the OpenTelemetry diagnostic logger, emitted before the result callback | The gate listens to that logger and counts the export as not confirmed |
| M3 | 5,000 records emitted at once: 2,560 delivered, the rest **dropped without any warning** | The emitter counts records in flight and reports drops. Refused requests are aggregated, so that an unauthenticated flood cannot push real events out |
| M4 | Export failure is reported in about 2.4 s when the collector is down and 2.6 s on 503 (internal retries), at once on 401, and at the configured timeout when it hangs | Exporter timeout set to 5 s |
| M5 | `z.object` silently **drops** unknown input fields; `z.strictObject` rejects them. A tool registered with no schema accepts any argument | ADR-0007 needs a strict schema on every tool, checked at load, including tools without input |
| M6 | `z.toJSONSchema(schema)` shows `additionalProperties: false` even for a non-strict object; only `{ io: "input" }` shows the difference | The load-time check uses `io: "input"` |
| M7 | When the SDK rejects invalid input, the tool handler never runs | ADR-0008 wants two events for every tool call, so `core` validates inside its own wrapper. The SDK receives the same schema with a pass-through validator; the schema published by `tools/list` is unchanged (measured) |
| M8 | An exception thrown by a tool is **sent to the client with its message** | The wrapper catches everything and returns a fixed text |
| M9 | GET and DELETE on the endpoint give 405; a body over the limit gives 413; the official client works in both protocol generations | Used as is, covered by tests |
| M10 | The SDK depends on `@opentelemetry/api ~1.9.0` and the logs SDK on `1.10.x`. npm installs 1.10.0 at the root and 1.9.1 under the MCP server package; both load, `npm audit` reports 0 vulnerabilities | No override. The SDK's own telemetry is off by default and stays off |
| M11 | The logs API is now part of `@opentelemetry/api` 1.10; the log exporter package is still marked experimental | `@opentelemetry/api-logs` is not needed; exact pins |
| M12 | The SDK handler logs to `console` unless given a logger | `core` passes its own logger |
| M13 | The same diagnostic is written for a warning with zero rejected records, and for a reply that is not JSON. With each export run in its own `AsyncLocalStorage` context, every diagnostic reached the export it belongs to, with several exports in flight and replies out of order | The gate reads the rejected count of that export only (3.3) |

### Not verified

- Whether Claude sends an `Origin` header, and which protocol revision it uses. Both are observed in S04 with the real client. If Claude sends an origin that is refused, the event of 3.4 shows `reason=origin`.

## 3. Approach

### 3.1 Files

```text
core/
├── config/load.ts            environment and secret files → typed, validated configuration
├── observability/
│   ├── events.ts             logEvent: OpenTelemetry record + stdout line, redaction
│   ├── exporter.ts           wraps the official OTLP exporter, reports each result to the gate
│   └── gate.ts               open or closed, from the time of the last confirmed export
├── auth/token.ts             bearer token check
├── server/
│   ├── manifest.ts           connector and tool types; checks made at load
│   ├── tools.ts              wrapper around every tool call
│   ├── http.ts               node:http server: /mcp and /healthz
│   └── start.ts              start-up and shutdown sequence
└── testing/contract.ts       contract suite, takes a manifest
connectors/
├── main.ts                   reads CONNECTOR, loads that connector only, calls core
├── registry.ts               name → lazy import
├── registry.contract.test.ts runs the suite on every registered connector
└── dummy/                    connector.ts, src/tools/ping.ts, tests/
```

Each `core/` module has a unit test file next to it. `core/smoke.unit.test.ts` is removed.

`main.ts` and `registry.ts` are in `connectors/` because `core/` never imports from there (ADR-0014). They hold no logic beyond choosing the connector.

### 3.2 Configuration

| Variable | Rule |
|---|---|
| `CONNECTOR` | required, a name of the registry |
| `AUTH_MODE` | required; `token` accepted, `oauth` refused with `reason=mode_not_implemented` (D1) |
| `AUTH_TOKEN` or `AUTH_TOKEN_FILE` | exactly one; 32 characters or more |
| `PUBLIC_BASE_URL` | required; `https`, or `http` on a loopback address for local runs |
| `OTEL_EXPORTER_OTLP_ENDPOINT` | required; without it the official exporter would silently use `localhost` |
| `OTEL_EXPORTER_OTLP_HEADERS` or `..._FILE` | optional, at most one of the two |
| `OTEL_SERVICE_NAME` | optional; if set, must equal `mcp-<connector>` |
| `OBS_STARTUP_TIMEOUT_S`, `OBS_FAIL_CLOSED_AFTER_S` | required, in seconds; 5 to 120 and 30 to 600 |
| `BUILD_SHA` | required; 40 hexadecimal characters |
| `PORT` | optional, 8080 |
| keys declared by the connector | required, plain or `_FILE` when declared secret |

All problems are reported together, by variable name and never with a value, then the process exits with code 1. A connector receives only the keys it declares. `LOG_LEVEL` is removed from `.env.example`: there is one level.

### 3.3 Observability gate

The gate holds two values, and is open only when both conditions are true:

| Value | Condition |
|---|---|
| `startupConfirmed` | the export of the batch that contains `server_started` was confirmed. No other export can set it |
| `lastConfirmedExportAt` | less than `OBS_FAIL_CLOSED_AFTER_S` old |

It therefore starts closed, and closes by itself if exports fail, hang or stop. An export is **confirmed** when the official exporter reports success (M1) and its reply is one of these (M2, M13):

| Reply of the collector | Confirmed |
|---|---|
| Full success | yes |
| Partial success, zero rejected records, with or without a warning | yes |
| Partial success, one or more rejected records | no |
| Anything that cannot be read | no |

All delays and durations use a monotonic clock (`performance.now()`), so a change of the system time cannot lengthen or shorten them. Calendar time is used only for event timestamps.

- **Start-up**: listen with the gate closed, emit `server_started` once, wait for its confirmation. If its export fails or `OBS_STARTUP_TIMEOUT_S` passes, exit with code 1, whatever other exports succeeded.
- **Heartbeat**: `export_heartbeat` every third of the grace period, starting after the start-up confirmation. Without it, an idle server could neither notice an outage nor reopen after one.
- **Closed**: `/mcp` answers 503 to authenticated requests and no tool code runs. `export_degraded` is written to stdout; `export_recovered` is exported on reopening. A tool whose code is already running finishes.
- **`/healthz`**: 503 until the start-up confirmation, then 200 with the state of the export. It stays 200 when the gate closes, so that the cluster does not restart a healthy process and Claude receives the explicit error. It is not routed from the internet (ADR-0015).
- **Shutdown** on `SIGTERM`: stop accepting, finish running calls, emit `server_stopped`, flush, exit.

This is a wrapper around the official exporter, not a custom transport (ADR-0013, invariant 5).

### 3.4 Request path

Order for `/mcp`, each step ending the request on failure:

1. `Host` and `Origin` against the host of `PUBLIC_BASE_URL`, with the SDK helpers: 403.
2. Bearer token: SHA-256 of both values, then `timingSafeEqual`. Failure: 401, `WWW-Authenticate: Bearer`, empty body. The request body is not read before this step.
3. Gate: 503. It is checked again before the tool runs (3.5).
4. Body limit of 1 MiB: 413. Then the SDK handler.

Any other path gives 404. `core` does not use the SDK's bearer helper: it returns an error description, and ADR-0004 asks for no detail.

Refusals of steps 1 and 2 are counted and reported as one `auth_rejected` event per reason and per 10 seconds, with a `count` (M3). Limiting the rate per client is left to the ingress (S04), which is where the client address is known.

### 3.5 Tool calls

The wrapper emits `tool_called`, validates the input, **checks the gate again**, runs the tool, and emits `tool_completed` with `duration_ms`, `outcome` and `code`. The second check comes immediately before the connector's code, with nothing asynchronous in between: the gate can close while the body is read or validated. If it is closed, no connector code runs and the client receives a tool error with `code=observability_unavailable`.

A tool reports an expected failure with `ToolError(code, message)`; anything else gives `code=internal` and a fixed text to the client (M8). A `ToolError` message is a sentence written in this repository, safe to show. Raw upstream errors, exception messages, user input and configuration values are never put in it. Error messages, arguments and results are never logged.

Checks at load, which stop the process: tool name starts with `<connector>_`, matches `[a-z0-9_]` and has at most 64 characters; `title`, `description` and a read-only declaration present; input schema strict at every level (M5, M6).

### 3.6 Events and redaction

Attribute names containing `password`, `secret`, `token`, `key` or `credential` are redacted (ADR-0013, invariant 7), and so is any value that contains a loaded secret.

The event table in `observability/README.md` names a field `zotero_key_read_only`: this rule would redact it. It becomes `upstream_access`, with `none`, `read_only` or `read_write`. The table is updated with the new events.

### 3.7 Contract tests

For every registered connector, through the real HTTP server and the official MCP client, in both protocol generations:

- no token, wrong token, and wrong scheme refused, with no tool code run;
- start-up refused for each missing required variable;
- `server_started` refused, partially rejected or unanswered, **while another export succeeds**: the gate stays closed and the process exits with code 1;
- gate closed: 503 and no tool code; served again after a confirmed export;
- gate closing **between HTTP admission and the tool**: no tool code, an explicit error, served again after recovery;
- unknown input field rejected, with both events emitted;
- every tool declares what 3.5 requires;
- with marker secrets loaded, no marker in any event, stdout line or response, including when a tool throws an error that contains one.

The in-memory exporter is accepted only through a parameter of the start function used by tests; no environment variable selects it (ADR-0013, invariant 10).

### 3.8 Also changed

`make run-local CONNECTOR=dummy` starts the server with the owner's `.env`; it exits if no collector answers.

ADR-0013, invariant 10, says that local runs use the chain started by `make obs-up`, which does not exist yet. **Temporary exception**: until a Story delivers it, and at the latest until S08 closes, a local run may use the owner's existing collector through the port-forward that `make obs-check` already needs. The rule that matters is unchanged: without a collector, the server does not start. `make obs-up` keeps failing with an explicit reason. The exception and its end are written in `observability/README.md`.

Coverage thresholds go from 0 to 90 % lines and 85 % branches (obligation carried from S01). `CLAUDE.md`, `CHANGELOG.md`, `.env.example`, the factory design and the Zotero design are updated.

## 4. ADR check

| ADR | How it is respected |
|---|---|
| 0004 | No open mode; both invalid and unimplemented modes stop the process; 401 without detail; constant-time comparison; no token issued |
| 0005 | The dummy tool is read-only, and undeclared tools are refused at load |
| 0006 | Exact pins and lockfile; short ADR-0018 for `zod` (D2) |
| 0007 | All configuration errors are fatal; strict schemas; no swallowed exception |
| 0008 | One logging helper; two events per call to a registered tool, including calls with invalid input. Its invariant 4 is met by `upstream_access` |
| 0009 | Tests use fake values and loopback addresses |
| 0012 | `core/` is sensitive: the PR needs a review of its exact head |
| 0013 | Sections 3.3, 3.5 and 3.6; M1 to M3 are the cases where the SDK alone would break it. Temporary exception to invariant 10 in 3.8 |
| 0014 | One connector per process, lazy loading, no import from `connectors/` in `core/` |
| 0015 | Tools do not import the HTTP layer; health endpoint separate from `/mcp` |

A call to a tool name that does not exist is answered by the SDK and emits no tool event.

## 5. Dependencies

All new, exact versions, latest on 2026-12-24.

| Package | Version | Why |
|---|---|---|
| `@modelcontextprotocol/server` | 2.6.0 | official SDK |
| `@modelcontextprotocol/node` | 2.1.3 | official adapter to `node:http`; brings `hono` and `@hono/node-server` |
| `@opentelemetry/api` | 1.10.0 | logs API |
| `@opentelemetry/sdk-logs` | 3.2.0 | log records and batching |
| `@opentelemetry/exporter-logs-otlp-http` | 0.303.0 | official OTLP exporter |
| `@opentelemetry/resources` | 3.2.0 | service name |
| `zod` | 4.6.7 | tool input schemas; already installed by the SDK (D2, ADR-0018) |
| `@modelcontextprotocol/client` (development only) | 2.6.0 | contract tests with the official client |

The first seven install without scripts and audit clean. Not added: a web framework, a logging library, a configuration library, `jose`.

## 6. Risks and rollback

| Risk | Answer |
|---|---|
| The partial-rejection signal is a log message of a pinned package (M2) and could change | A test against a real HTTP response fails if an upgrade changes it |
| The collector being down stops every tool | Intended by ADR-0013; the grace period absorbs short outages |
| The heartbeat adds log volume: 4,320 records a day with a 60-second grace period | Accepted; it is the evidence that the connector is alive |
| SDK and OpenTelemetry packages were published 7 and 8 days ago | Exact pins, lockfile, `npm ci --ignore-scripts`, official publishers only |
| `Origin` or `Host` check refuses the real client | Seen in S04, before any real connector exists |

Rollback: revert the PR. Nothing is deployed by this Story.

## 7. Test plan

1. Unit tests per module and the contract suite of 3.7, all on loopback, within the one-minute budget of the fast tier.
2. Failure cases of M1 to M3 and M13 against a local HTTP server: 200, 401, 503, each reply of the table in 3.3, no answer, and two exports in flight with different results.
3. System clock changed during the grace period: the gate does not move.
4. Each contract test is seen failing once, by breaking the code it protects; the list goes in the PR.
5. Manual run with `make run-local CONNECTOR=dummy`: exits with code 1 when no collector answers.
6. `make qa`, `make test-cov`, `make security`, `make script-tests`, and CI.

## 8. Success criteria

1. The official client lists and calls `dummy_ping` in both protocol generations.
2. Every contract test of 3.7 passes for `dummy`, and has been seen failing.
3. The server never serves a tool, and exits, if `server_started` itself is not confirmed.
4. No connector code starts while the gate is closed; tools resume without a restart.
5. Coverage thresholds enforced in `vitest.config.ts`; `make qa` and CI green.
6. Adding a connector needs a folder and one registry line, with no change in `core/`.

## 9. Decisions

Approved in the manual review `1fc0e52a`.

| # | Decision |
|---|---|
| D1 | `token` only; `oauth` is refused at start-up until a Story needs it. Claude accepts a fixed header on every plan; S04 proves it with the real client |
| D2 | `zod` used directly for tool inputs, recorded in a short ADR-0018. The SDK already installs it; plain JSON Schema would leave TypeScript types that nothing checks against the schema |
| D3 | The test connector is `dummy`. From S08 it is no longer deployed, but it stays in the repository as the permanent reference that tells a fault of the core from a fault of a connector |
| D4 | No local observability chain in this Story, with the temporary exception of 3.8. S03 proves that the collector accepts the export; S04 proves that the events reach Loki and are read in Grafana |

---

## Verdict

**Verdict**: `PASSED` · **Date**: 2026-12-24 · **Committee session**: `3ad36d41` · **Meeting**: `meeting#280`

**Blockers**: None.

**Review**: manual and independent, of revision 2 at commit `e7d4a2a`. Revision 1 was rejected in the manual review `1fc0e52a` (`meeting#279`).

**Owner decision**:

**Waiver**:
