# Observability

Applies ADR-0013: OpenTelemetry → collector → Loki → Grafana, and no run without the full chain.

- `dashboards/` — Grafana dashboards as JSON, provisioned, never edited by hand. No address in these files.
- `dev/` — local chain for development (`make obs-up`), delivered by a Story with pinned image versions.

## Events

| Event | When | Fields |
|---|---|---|
| `server_started` | start-up, must be accepted by the collector or the process exits | `version`, `auth_mode`, `upstream_access` (`none`, `read_only`, `read_write`) |
| `server_stopped` | clean shutdown | |
| `export_heartbeat` | every third of the grace period, so that an idle server notices an outage | |
| `auth_rejected` | requests refused before any tool code: one event per code and per 10 seconds | `code` (`host`, `origin`, `missing`, `malformed`, `invalid`), `count` |
| `tool_called` / `tool_completed` | around every tool call | `tool`, `request_id`, `duration_ms`, `outcome` (`ok`, `error`, `cancelled`), `code`, `error_type` (class name of an unexpected error) |
| `zotero_backoff` | the Zotero API asked to slow down | `delay_s` |
| `export_degraded` / `export_recovered` | no confirmed export for longer than the grace period, and back | `since_s` |
| `export_records_dropped` | records refused because the export queue was full | `count` |
| `library_log` | a library logged a warning or an error: one event per logger and level, per 10 seconds; its text is never kept. Those of the OpenTelemetry packages, and those that any library logs in the thread that runs an export, go to stdout only | `logger`, `level`, `count` |
| `config_invalid`, `server_start_refused` | the process does not start; stdout only | `variable`, `reason` |
| `skill_invoked` / `skill_completed` | governance skills | `skill`, `outcome`, `duration_s` |

Every exported event carries `build_sha`; the two stdout-only events above do not, because they precede a valid configuration. The service name is `mcp-<connector>`.

An export counts as confirmed only on proof: status 200, a protobuf reply that parses with no unknown field, and no rejected record. The official exporter alone calls any status from 200 to 399 a success.

Never in a field: keys, tokens, header values, query text, item content, addresses.

## Configuration

Standard OpenTelemetry variables, set on the deployment machine only: `OTEL_EXPORTER_OTLP_ENDPOINT`, `OTEL_EXPORTER_OTLP_HEADERS`, `OTEL_SERVICE_NAME`. Project variables: `OBS_STARTUP_TIMEOUT_S`, `OBS_FAIL_CLOSED_AFTER_S`. `OTEL_SERVICE_NAME` is optional and must equal `mcp-<connector>`. Any other `OTEL_*` variable is refused: some turn the export off or redirect it.

## Local runs: temporary exception to ADR-0013, invariant 10

Local runs should use the chain started by `make obs-up`, which no Story has delivered yet. Until then, and at the latest until `CVN-N016-EA-S08` closes, `make run-local` may use the owner's existing collector through the port-forward that `make obs-check` needs. The server still refuses to start without a collector. Accepted in the review `3ad36d41` of the first plan of `CVN-N016-EA-S03`.
