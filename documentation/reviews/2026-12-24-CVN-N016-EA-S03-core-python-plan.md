# Plan — CVN-N016-EA-S03 — Core part 1 in Python: configuration, observability gate, authentication, MCP endpoint, dummy connector, contract tests

**Story**: `CVN-N016-EA-S03` · **wp**: `wp#279` · **Issue**: #5 · **Date**: 2026-12-24 · **Revision**: 2 (2026-12-26: eight clarifications asked by the plan review, in 3, 4.1, 4.3, 4.4, 4.5 and 4.6)

**Why this Story is reopened**: the first version was written in TypeScript (PR #26, closed without merging). ADR-0000 requires Python. The behaviour accepted in the plan review `3ad36d41` is kept. The findings of the PR review `b18c1b70` (B1, M1, M2, M3) are part of this plan from the start: see section 4.

## 1. Goal and scope

mcp-factory produces self-hosted remote MCP servers ("connectors") that Claude calls over HTTPS. All connectors share the package `core/`; each one runs as its own process and container on the owner's cluster, behind an ingress. The repository has a Python 3.14.11 toolchain (uv, Ruff, mypy strict, pytest, import-linter) and no server code yet.

**Delivers**: the first running server. It loads one connector, refuses to start on bad configuration or without a working observability export, authenticates every request to `/mcp`, stops serving tools when the export has been failing too long, and serves a `dummy` connector with one tool, `dummy_ping`. A contract test suite runs against every registered connector.

**Out of scope**

| Not here | Where |
|---|---|
| Container, Helm chart, ingress, adding the connector in Claude | S04 |
| Upstream HTTP client, fake upstream, contract tests on upstream hosts and truncation | S05 |
| Any Zotero code | S06 and later |
| `oauth` authentication mode | a Story of its own, if a need appears |
| Local collector, Loki and Grafana (`make obs-up`) | a later Story |

## 2. Decisions for the owner

Decisions D1 to D4 of the first plan stand: `token` mode only; permanent `dummy` connector; no local observability chain in this Story. D2 (Zod) becomes P1. New choices, due to Python:

| # | Proposal | Why | Rejected |
|---|---|---|---|
| P1 | **Pydantic** for tool inputs, recorded in ADR-0018 | One model gives the validation, the published JSON Schema and the types. The MCP SDK already installs it | Hand-written JSON Schema: nothing would check it against the types |
| P2 | The SDK's **low-level server** (`mcp.server.lowlevel.Server`) | It leaves to `core` what must be ours: strict validation, two events per call, the gate just before the tool, no exception text to the client | `MCPServer`, which builds and validates tools itself from function signatures |
| P3 | **uvicorn** as HTTP server, with a small ASGI layer of ours in front of the SDK application | The SDK already installs it. Our layer needs no framework | FastAPI: a framework for two routes |
| P4 | Read the collector's reply through the exporter's documented **`session`** option | Gives the status and the body of every reply. No custom transport, no patch | Trusting the exporter's result: see measurement M1 |

## 3. Verified facts

Checked on 2026-12-24. "Measured" means run on Python 3.14.11 with the versions of section 6, in a throwaway folder, against local servers only, except M4.

### From documentation

| Fact | Source |
|---|---|
| Latest MCP revision is `2026-07-28`: no session, no GET stream. Servers must validate `Origin` and answer 403 when it is invalid | [transport](https://modelcontextprotocol.io/specification/2026-07-28/basic/transports/streamable-http.md) |
| Claude can send a fixed `Authorization` header to a custom connector on every plan | [authentication](https://claude.com/docs/connectors/building/authentication.md) |
| Tool names have at most 64 characters; read-only tools declare `title` and `readOnlyHint: true` | [review criteria](https://claude.com/docs/connectors/building/review-criteria.md) |
| The low-level server and the HTTP application are documented parts of the SDK | [Python SDK](https://py.sdk.modelcontextprotocol.io/v2/) |

### Measured

| # | Observation | Consequence |
|---|---|---|
| M1 | The official exporter reports **success for any status from 200 to 399**, whatever the body: 202, 204, 302, an HTML page, and a partial rejection | Its result is necessary, never sufficient (4.1) |
| M2 | `force_flush()` returns `True` even when the export failed | The gate never uses it |
| M3 | The batch processor sends **one batch at a time, from one worker thread**, retries included | The last reply seen belongs to the export in progress; no correlation mechanism is needed |
| M4 | The owner's real collector answers an accepted request with 200, `application/x-protobuf` and the body `0A 00`. Tested with a request that contains no record | This reply is accepted by 4.1 |
| M5 | An unknown field is ignored by the protobuf parser: the body `08 01` parses as a full success | Unknown fields are refused |
| M6 | 5,000 records emitted at once: 2,560 delivered, the rest dropped | `core` counts the queued records and refuses above the limit (4.6) |
| M7 | Failure is reported in about 1 s when the collector is down, on 503 and when it hangs, with a timeout of 1 s | Exporter timeout set to 5 s |
| M8 | An SDK handler that raises: the client gets "Internal server error", but the **exception text goes to the Python log** | The wrapper catches everything; `core` takes over Python logging (4.6) |
| M9 | The low-level server does not check arguments nor tool names: unknown fields and an unknown tool both reach the handler | `core` does both |
| M10 | Pydantic ignores unknown fields by default, a strict model accepts a loose nested model, and its messages quote the refused value | Schemas checked at load at every level; messages never forwarded |
| M11 | In strict mode, dates and enumerations sent as JSON text are refused by `model_validate` and accepted by `model_validate_json`; `"1"` for an integer is refused by both | Inputs are validated as JSON |
| M12 | uvicorn catches `SIGTERM` and raises it again once stopped: without a handler of our own, the process died before its shutdown ended | `core` handles the signals (4.7) |
| M13 | After `SIGTERM`, a running call is finished and answered | Used as is |
| M14 | Both protocol generations work with the official client. GET and DELETE give 405, a body over the limit 413, a bad `Origin` 403, a bad `Host` 421 | Used as is; our layer answers first, with 403 for both headers (4.4) |
| M15 | The exporter's HTTP library reads proxy variables and `.netrc`, which may replace the authorization header | Turned off (`trust_env = False`) |
| M16 | All packages install from wheels on Python 3.14.11; `uv audit` reports nothing on 62 packages | |
| M17 | `requests` calls the response hook **before** it reads the body, even without `stream=True`. With a body sent over 2 s, the hook ran at 0.00 s, body unread, and the call returned at 1.83 s | The hook can limit the read (4.1); streaming need not be forced |

### Not verified

- Whether Claude sends an `Origin` header, and which protocol revision it uses: observed in S04 with the real client. Both cases are served (4.4).
- What the Python SDK recommends for authorization servers. The Zotero design cites the TypeScript SDK; the statement is checked again and corrected in this Story.

## 4. Approach

### 4.1 Observability gate

The gate is open only when both conditions are true. It starts closed.

| Value | Condition |
|---|---|
| start-up confirmed | the batch that contains `server_started` was confirmed; no other export can set it |
| last confirmed export | less than `OBS_FAIL_CLOSED_AFTER_S` ago, on a monotonic clock |

**An export is confirmed only on positive proof** (answers B1 of `b18c1b70`). All of these must hold for that export:

1. the exporter returns success;
2. a reply was seen, and the last one has status 200 exactly;
3. its content type is `application/x-protobuf`;
4. its body parses as `ExportLogsServiceResponse`, with no unknown field. They are counted with protobuf's public `UnknownFieldSet`, on the message and on its `partial_success`; it works with the C engine (upb), and `0A 00` gives zero. Nothing is serialised again or compared by size;
5. `rejected_log_records` is 0. A warning text with zero rejected records is accepted.

An empty body with the right content type is accepted: it is the protobuf form of a full success. Anything else, including no reply seen, is not confirmed.

Two parts of `core/observability/exporter.py` share the work:

- **A wrapper around the official exporter**, given to the batch processor in its place. Its `export(batch)` covers one complete export, retries included. Before calling the official exporter, it clears the state and sets the time limit. It also receives the records as Python objects, so it knows the event names of the batch: this is how the batch that contains `server_started` is recognised, and an export of `auth_rejected` or `library_log` alone cannot open the gate.
- **A response hook** on the `requests` session given to the exporter (P4). It sees each HTTP attempt and keeps the proof of the last one only. It never needs to know which records were sent.

The exporter keeps its own transport and retries. `requests` calls the hook before it reads the body (M17). The hook reads the body itself, with a total time limit of 5 seconds per export and a size limit of 64 KiB: the timeout of `requests` only limits the silence between two reads, so a reply sent byte by byte would hold the only export thread.

Each result carries the time at which the export ended; the gate counts from that time, not from the moment the event loop handles it.

- **Start-up**: listen with the gate closed, emit `server_started` once, wait for its confirmation. On failure or after `OBS_STARTUP_TIMEOUT_S`, exit with code 1, whatever other exports succeeded.
- **Heartbeat**: `export_heartbeat` every third of the grace period, one at a time, with a bounded wait so that a lost heartbeat never prevents the next one.
- **Closed**: `/mcp` answers 503 to authenticated requests and no tool code starts. `export_degraded` goes to stdout; `export_recovered` is exported on reopening.
- **`/healthz`**: 503 until the start-up confirmation, then 200 with the export state, so that the cluster does not restart a healthy process. Not routed from the internet (ADR-0015).

The worker thread passes each export result to the event loop, which alone reads and writes the gate: no lock is needed.

### 4.2 Files

```text
core/
├── config/load.py            environment and secret files → validated, immutable configuration
├── observability/
│   ├── events.py             log_event: OpenTelemetry record + stdout line, redaction
│   ├── exporter.py           official exporter + proof of 4.1
│   └── gate.py               open or closed
├── auth/token.py             bearer token check
├── server/
│   ├── manifest.py           Connector, Tool, ToolInput, ToolError; checks made at load
│   ├── tools.py              wrapper around every tool call
│   ├── http.py               ASGI layer: /mcp and /healthz
│   └── start.py              start-up, heartbeat, shutdown
└── testing/                  fake collector, manual clock, contract suite
connectors/
├── main.py                   reads CONNECTOR, loads that connector only, calls core
├── registry.py               one function per connector, with its import inside
├── test_registry.py          runs the contract suite on every registered connector
└── dummy/                    connector.py, tools/ping.py, tests/
```

Each module has its test file next to it. `core/test_smoke.py` is removed.

### 4.3 Configuration

| Variable | Rule |
|---|---|
| `CONNECTOR` | required, a name of the registry |
| `AUTH_MODE` | required; `token`; `oauth` refused with `reason=mode_not_implemented` |
| `AUTH_TOKEN` or `AUTH_TOKEN_FILE` | exactly one; 32 characters or more |
| `PUBLIC_BASE_URL` | required; `https`, or `http` on a loopback address |
| `OTEL_EXPORTER_OTLP_ENDPOINT` | required |
| `OTEL_EXPORTER_OTLP_HEADERS` or `..._FILE` | optional, at most one |
| `OTEL_SERVICE_NAME` | optional; if set, must equal `mcp-<connector>` |
| `OBS_STARTUP_TIMEOUT_S`, `OBS_FAIL_CLOSED_AFTER_S` | required; 5 to 120 and 30 to 600 seconds |
| `BUILD_SHA` | required; 40 hexadecimal characters |
| `PORT` | optional, 8080 |
| keys declared by the connector | required, plain or `_FILE` when declared secret |

- **Any other `OTEL_*` variable is refused.** Some would silently change the export: `OTEL_SDK_DISABLED` turns it off, others redirect or compress it.
- **A secret shorter than 8 characters is refused** (M3 of `b18c1b70`). Below that, redacting its value would damage ordinary text, and not redacting it would leak it. The rule covers connector secrets and collector header values.
- **End of line in a secret file**: one final `\n` or `\r\n` is removed when the file is read, before the length checks and before the value is kept for redaction. What remains is never trimmed silently: any other space or line break at the start or end of a secret stops the process, whether it comes from a file or a variable. The access token accepts no space at all. For the collector headers, the spaces around each `name=value` pair are separators, as in the OpenTelemetry format; a space inside the encoded value is refused at either end.
- All problems are reported together, by variable name and never with a value; exit code 1. Pydantic is not used here (M10).
- A connector receives only the keys it declares.

### 4.4 Request path

Order for `/mcp`; each step ends the request on failure:

1. `Host` and `Origin` against `PUBLIC_BASE_URL`. An invalid or missing `Host` gives 403. **A missing `Origin` is accepted**: only browsers send it, and the token is still required. An `Origin` that is present and invalid, `null` included, gives 403. The SDK's own check stays active behind, with the same values; its 421 for a bad `Host` (M14) is therefore never seen by a client.
2. Bearer token: SHA-256 of both values, then `hmac.compare_digest`. Failure: 401, `WWW-Authenticate: Bearer`, empty body. The request body is not read before this step.
3. Gate: 503.
4. SDK application, stateless, JSON replies, body limit of 1 MiB.

Any other path gives 404. The refusals of steps 1 and 2 are reported as one `auth_rejected` event per reason and per 10 seconds, with a count, so that a flood of requests cannot fill the export queue (M6). Limiting the rate per client is left to the ingress (S04).

### 4.5 Tool calls

Order of a call:

1. The tool is looked up by name. Unknown: `core` answers `unknown_tool`, the wrapper is not entered and no event is emitted.
2. `tool_called` is emitted.
3. The input is validated.
4. **The gate is checked again.**
5. The tool runs.
6. `tool_completed` is emitted, with `duration_ms`, `outcome` and `code`, whatever the result of steps 3 to 5.

Tools are coroutines, run on the main event loop, never in a thread pool. Nothing asynchronous happens between step 4 and the first line of the connector's code.

**Validation as JSON** (M11): the SDK gives the arguments as a Python dictionary, already decoded. `core` writes it back to JSON with `json.dumps` and calls `model_validate_json(..., strict=True)`. Dates and enumerations sent as text are accepted, and every other conversion stays refused. The body limit of 1 MiB bounds the cost.

**Error texts come from `core` only** (M1 of `b18c1b70`). A tool raises `ToolError(code)`, where `code` belongs to a closed list; `core` owns the sentence sent to the client. A connector has no way to send its own text. This Story needs four codes: `invalid_input`, `observability_unavailable`, `unknown_tool` and `internal`; S05 adds those of the upstream errors. Any other exception gives `internal`. Messages, arguments, results and exceptions are never logged.

Checks at load, which stop the process: name starting with `<connector>_`, made of `[a-z0-9_]`, 64 characters at most; `title`, `description` and a read-only declaration present; every object of the input schema refuses unknown fields. Tool inputs derive from `ToolInput`, a strict model that forbids them.

### 4.6 Events and logs

- Attribute names containing `password`, `secret`, `token`, `key` or `credential` are redacted (ADR-0013, invariant 7), and so is any value that contains a loaded secret.
- Python's own logging is routed to `core`: a record of level warning or above from a library becomes the event `library_log` with its logger name and level, **never its text**, aggregated like `auth_rejected`. Records of the OpenTelemetry packages go to stdout only, because exporting them would feed the failure they describe. uvicorn's access log is off.
- **Full queue** (M6): the limit is 2,048 records waiting for export, the size of the processor's queue. `core` counts them before handing them over, and the count goes down when their export starts. Above the limit, an event is written on stdout only and counted as lost. `export_records_dropped`, with the count, is sent once, when there is room again: it never feeds a full queue. `/mcp` is not refused for this reason: a queue that stays full means that exports fail, and the gate then closes at the end of the grace period.
- The event table of `observability/README.md` is updated; `zotero_key_read_only` becomes `upstream_access`, since its old name would be redacted.

### 4.7 Shutdown

`core` handles `SIGTERM` and `SIGINT` from before the start-up sequence, by overriding uvicorn's `capture_signals` method (M12): stop accepting, finish the running calls, emit `server_stopped`, flush, exit with code 0. The whole sequence has a time limit.

### 4.8 Contract tests

For every registered connector, through the real HTTP server and the official client, in both protocol generations:

- no token, wrong token, wrong scheme: refused, no tool code run;
- start-up refused for each missing required variable;
- `server_started` refused, partially rejected or unanswered, **while another export succeeds**: gate closed, exit code 1;
- **each invalid reply of section 7, at start-up and during recovery**: the gate neither opens nor reopens;
- gate closed: 503 and no tool code; served again after a confirmed export;
- gate closing between HTTP admission and the tool: no tool code, explicit error, served again after recovery;
- **a heartbeat that gets no answer: the next one is sent, and a valid confirmation reopens the gate** (M2 of `b18c1b70`);
- unknown input field refused, with both events emitted;
- every tool declares what 4.5 requires;
- with marker secrets loaded, no marker in any event, stdout line, library log or response, including when a tool raises an exception that contains one.

### 4.9 Also changed

- `make run-local CONNECTOR=dummy` starts the server with the owner's `.env`, and exits if no collector answers. Temporary exception to ADR-0013, invariant 10, already accepted: until `make obs-up` exists, and at the latest until S08 closes, a local run may use the owner's collector through the port-forward.
- Coverage thresholds: 90 % of lines and branches together (obligation from S01).
- `.env.example`, `CLAUDE.md`, `core/README.md`, factory and Zotero designs, `CHANGELOG.md`, `observability/README.md`.

## 5. ADR check

| ADR | How it is respected |
|---|---|
| 0000 | Python only |
| 0004 | No open mode; 401 without detail; constant-time comparison; no token issued |
| 0005 | Read-only tool; an undeclared tool is refused at load |
| 0006 | Exact pins, lockfile, wheels only; new **ADR-0018** for Pydantic. uvicorn, `requests`, `protobuf` and `opentelemetry-proto` are used directly but already come with the two official SDKs; ADR-0018 records them too |
| 0007 | All configuration errors fatal; strict inputs; no swallowed exception |
| 0008 | One logging helper; two events per call to a registered tool |
| 0009 | Fake values and loopback addresses only |
| 0012 | `core/` is sensitive: PR review of the exact head |
| 0013 | 4.1 and 4.6; official exporter kept; the in-memory exporter is not used |
| 0014 | One connector per process; import contracts already enforced |
| 0015 | Tools do not import the HTTP layer |

A call to an unknown tool emits no tool event, but is answered by `core` with `unknown_tool`.

## 6. Dependencies

Runtime, exact versions, latest on 2026-12-24:

| Package | Version | Why |
|---|---|---|
| `mcp` | 2.4.1 | official SDK |
| `opentelemetry-api`, `opentelemetry-sdk` | 1.46.2 | log records and batching |
| `opentelemetry-exporter-otlp-proto-http` | 1.46.2 | official exporter |
| `opentelemetry-proto`, `protobuf` | 1.46.2, 7.37.1 | reading the collector's reply |
| `requests`, `urllib3` | 2.34.2, 2.8.1 | the session given to the exporter, and the time limit on the reply |
| `pydantic` | 2.14.4 | tool inputs (P1) |
| `uvicorn` | 0.58.0 | HTTP server (P3) |

The last four rows of this table are already installed by the first three: declaring them adds no package. 43 packages at run time in all.

Development: `httpx2` 2.18.2 and `anyio` 4.16.0, both already installed by the SDK, for raw HTTP and `async` tests; `types-protobuf` 7.37.0.20261223, the only new package.

Not added: a web framework, a logging or configuration library, `pytest-asyncio`.

## 7. Test plan

1. Unit tests per module and the contract suite, on loopback, within the one-minute budget.
2. Replies of the collector, each tested at start-up and in recovery:

| Reply | Confirmed |
|---|---|
| 200 protobuf: empty, `0A 00`, or warning with zero rejected | yes |
| 200 protobuf: 1 rejected or more, or a negative count | no |
| 200 protobuf: unreadable, unknown field, truncated | no |
| 200 with JSON `{}`, HTML, or no content type | no |
| 202, 204, 302, 401, 503 | no |
| 503, then a valid 200 on the exporter's retry | yes |
| No answer, connection refused | no |

3. System clock changed during the grace period: the gate does not move.
4. **Each protection is seen failing once**, by breaking the code it covers; the list goes in the PR.
5. `SIGTERM` during start-up, at rest, and during a call.
6. Manual run with `make run-local CONNECTOR=dummy`, with the real collector and without it.
7. `make qa`, `test-cov`, `security`, `script-tests`, and CI.

## 8. Risks and rollback

| Risk | Answer |
|---|---|
| A future collector adds a field to its reply: the gate would close (rule 4 of 4.1) | Loud and safe; the collector is the owner's, and the fix is one upgrade |
| The reply hook stops being called after an upgrade | No reply seen means not confirmed: the server refuses to start, and the tests fail first |
| A collector that sends its reply *headers* byte by byte still holds the export thread | The gate closes and stays closed: safe, but a restart is needed. Limiting this too needs a custom transport, excluded by P4 |
| `capture_signals` changes in uvicorn | Exact pin, and the shutdown tests |
| The collector being down stops every tool | Intended by ADR-0013; the grace period absorbs short outages |
| `mcp` 2.4.1 was published yesterday | Exact pin, lockfile with hashes, official publisher |

Rollback: revert the PR. Nothing is deployed by this Story.

## 9. Success criteria

1. The official client lists and calls `dummy_ping` in both protocol generations.
2. Every contract test passes for `dummy`, and has been seen failing.
3. The server never serves a tool, and exits, if `server_started` is not confirmed by a valid reply.
4. No connector code starts while the gate is closed; tools resume without a restart.
5. Coverage threshold enforced; `make qa` and CI green.
6. Adding a connector needs a folder and one registry entry, with no change in `core/`.

---

## Verdict

**Verdict**: · **Date**: · **Committee session**: · **Meeting**:

**Blockers**:

**Owner decision**:

**Waiver**:
