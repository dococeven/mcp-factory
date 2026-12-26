# ADR-0018 — Tool inputs use Pydantic; libraries brought by the official SDKs are declared

**Status**: `active`
**Date**: 2026-12-24
**Introduced by**: `CVN-N016-EA-S03`

---

## Context

ADR-0007 requires strict validation of tool inputs. ADR-0006, invariant 5, limits runtime dependencies to the MCP SDK, OpenTelemetry and what authentication needs, and asks for an ADR for anything else. The two official SDKs already install Pydantic, uvicorn, `requests`, `urllib3` and `protobuf`, and the core uses them directly.

## Decision

Each tool describes its input with one Pydantic model, which gives the validation, the published JSON Schema and the Python types. The core also uses directly:

- `uvicorn`, to serve HTTP;
- `requests`, for the session given to the official OTLP exporter, through which the collector's reply is read;
- `urllib3`, the transport of `requests`, to limit the time spent reading that reply;
- `protobuf` and `opentelemetry-proto`, to parse it.

These packages are declared in `pyproject.toml` with exact versions, like any other direct dependency.

## Invariants

- **Invariant 1**: Every tool input derives from `ToolInput`, and every object of its JSON Schema refuses unknown fields, at every level. By default Pydantic ignores them silently. Checked at start-up.
- **Invariant 2**: Inputs are validated in strict mode, without conversion between types, whatever a model declares.
- **Invariant 3**: The text of a Pydantic error is neither logged nor sent to the client: it quotes the refused value.
- **Invariant 4**: Configuration is not validated with Pydantic, for the same reason.
- **Invariant 5**: `requests` and `urllib3` are used only for the OTLP exporter, never to call a vendor.

## Alternatives rejected

- **Hand-written JSON Schema**: nothing would check it against the Python types.
- **Using these packages without declaring them**: an SDK upgrade could change or remove them unseen.
- **A web framework (FastAPI)**: a new dependency for two routes.

## Consequences

- **Positive**: No package is added to the installed tree; types, schema and validation cannot diverge.
- **Negative**: These versions must be upgraded together with the two SDKs.
- **Neutral**: `httpx2`, also brought by the MCP SDK, is used by the tests only.

## Rollback

Replace the models in `connectors/*/tools/`, and the parts of `core/server/manifest.py` and `core/server/tools.py` that use Pydantic.

## References

- Plan: `documentation/reviews/2026-12-24-CVN-N016-EA-S03-core-python-plan.md`, choices P1, P3 and P4
- Related ADRs: 0000, 0006, 0007, 0013
