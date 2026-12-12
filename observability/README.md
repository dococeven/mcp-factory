# Observability

Applies ADR-0013: OpenTelemetry → collector → Loki → Grafana, and no run without the full chain.

- `dashboards/` — Grafana dashboards as JSON, provisioned, never edited by hand. No address in these files.
- `dev/` — local chain for development (`make obs-up`), delivered by a Story with pinned image versions.

## Events

| Event | When | Fields |
|---|---|---|
| `server_started` | start-up, must be accepted by the collector or the process exits | `build_sha`, `version`, `auth_mode`, `zotero_key_read_only` |
| `auth_rejected` | unauthenticated or invalid request | `code`, `request_id` |
| `tool_called` / `tool_completed` | around every tool call | `tool`, `request_id`, `duration_ms`, `outcome`, `code` |
| `zotero_backoff` | the Zotero API asked to slow down | `delay_s` |
| `export_degraded` / `export_recovered` | export failing beyond the grace period, and back | `since_s` |
| `skill_invoked` / `skill_completed` | governance skills | `skill`, `outcome`, `duration_s` |

Never in a field: keys, tokens, header values, query text, item content, addresses.

## Configuration

Standard OpenTelemetry variables, set on the deployment machine only: `OTEL_EXPORTER_OTLP_ENDPOINT`, `OTEL_EXPORTER_OTLP_HEADERS`, `OTEL_SERVICE_NAME`. Project variables: `OBS_STARTUP_TIMEOUT_S`, `OBS_FAIL_CLOSED_AFTER_S`.
