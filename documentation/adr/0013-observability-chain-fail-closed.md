# ADR-0013 — The full observability chain is mandatory: no run without it

**Status**: `active`
**Date**: 2026-12-12
**Introduced by**: initial project setup

---

## Context

The server runs unattended on a NAS and is reachable from the internet. The owner supervises all his systems from one place: OpenTelemetry at the source, an OpenTelemetry Collector, Loki for storage and Grafana as the single entry point. A service that runs without reaching that chain is invisible: an intrusion attempt, a failing tool or a misconfiguration would go unnoticed.

## Decision

The server emits structured events through the OpenTelemetry API and exports them over OTLP to a collector, which forwards them to Loki, where they are read in Grafana. The chain is a precondition for running, at three levels: the process, the deployment and the governance skills. Any break in the chain stops the run instead of degrading silently.

## Invariants

- **Invariant 1**: **Process, start-up**: the server refuses to start if the OTLP export is not configured, or if the `server_started` event is not accepted by the collector within the start-up timeout.
- **Invariant 2**: **Process, runtime**: if exports have failed continuously for longer than the configured grace period, `/mcp` answers with an explicit unavailable error and no tool code runs, until an export succeeds again. The health endpoint reports the state.
- **Invariant 3**: **Deployment**: a deployment is not finished, and the connector is not added or kept in Claude, until the `server_started` event carrying the deployed build SHA is found in Loki through Grafana. A Story cannot move to `Tested` without that evidence.
- **Invariant 4**: **Skills**: every governance skill starts with `make obs-check` and stops if it fails; it emits `skill_invoked` and `skill_completed` events.
- **Invariant 5**: **Standard API only**: events and spans use the OpenTelemetry API and standard `OTEL_*` configuration; no custom transport, no direct push to Loki from the server.
- **Invariant 6**: **Golden fields**: `event`, `tool`, `outcome`, `code`, `duration_ms`, `request_id`, `build_sha`, `auth_mode`; `event` and the service name are promoted to Loki labels by the collector.
- **Invariant 7**: **No secrets, no library content** in any attribute (ADR-0008); attribute names matching password, secret, token, key or credential are redacted by the emitter.
- **Invariant 8**: **Dashboards are code**: the Grafana dashboard for this service is a JSON file under `observability/dashboards/`, provisioned, never edited by hand in Grafana. It contains no address.
- **Invariant 9**: **Collector address and credentials** are runtime configuration on the deployment machine; they never appear in this repository (ADR-0009).
- **Invariant 10**: **Tests** use the in-memory exporter and need no chain; this is the only context where the chain is not required. Local runs use the local chain started by `make obs-up`.

## Alternatives rejected

- **Best-effort telemetry**: a broken chain would be discovered only when the logs are needed.
- **Container stdout scraped by an agent on the NAS**: a second mechanism to operate, and no start-up guarantee that events arrive.
- **A hosted observability service**: a third party receiving traces of personal library use.

## Consequences

- **Positive**: Nothing runs unobserved; the owner supervises this service where he supervises everything else.
- **Negative**: Availability now depends on the collector being reachable from the NAS; an outage of the chain stops the connector. More dependencies than a log-to-stdout server.
- **Neutral**: Traces can be added later on the same chain without changing the application code path.

## Rollback

Relax invariant 2 to a warning through a superseding ADR if the chain proves less available than the service needs; invariants 1 and 3 should stay.

## References

- Design: `documentation/connectors/zotero/design.md`
- Index: `documentation/adr/index.md`
- Runbook: `documentation/runbooks/deploy-synology.md`
