# core

Shared, vendor-neutral code of the factory (`documentation/design/factory.md`, ADR-0014). It never imports from `connectors/`.

| Folder | Content |
|---|---|
| `config/` | loads and validates the environment and secret files; reports every problem by variable name |
| `observability/` | events, confirmed export, and the gate that decides whether tools may run |
| `auth/` | bearer token check |
| `server/` | connector manifest, tool wrapper, HTTP server, start-up and shutdown |
| `testing/` | harness and contract tests that every connector passes |

Start-up: check the connector, load the configuration, listen with the gate closed, export `server_started`, and serve only once the collector accepted it. The upstream HTTP client comes with `CVN-N016-EA-S05`.
