# Fallback target: deployment on a Synology NAS

> Not the current deployment target. ADR-0015 places connectors on the Kubernetes cluster; this page is kept as the description of the fallback (ADR-0003, superseded). It was never validated.

Status: **draft, not yet validated on a real machine.** Each step below must be confirmed during milestones 3 and 4, and this file corrected as you go.

## What is known

- Container Manager is Synology's container package. Its current version requires DSM 7.2.1 or later. Its Project tab runs Docker Compose files.
- The container engine shipped by Synology is old. Keep the images small and rebuild them regularly.
- Tailscale's official container image can be configured for Serve and Funnel with a JSON file passed through `TS_SERVE_CONFIG`.
- Tailscale Funnel: public HTTPS on ports 443, 8443 or 10000 only; hostnames under the tailnet's `ts.net` domain; requires MagicDNS, HTTPS certificates and the `funnel` node attribute in the tailnet policy; available on all plans; still labelled beta; bandwidth-limited. A Funnel URL is public: anyone who knows it can send requests, so the MCP server's own authentication is the only gate.
- The Tailscale package in Synology's Package Center is no longer supported by Tailscale. This deployment does not use it: Tailscale runs as a container next to the server.
- Cloudflare Tunnel is the alternative. A stable hostname needs a domain whose DNS is managed by Cloudflare; without one, only temporary test tunnels with changing addresses are available.

## What is not known yet

- Whether Funnel works from a container on DSM. Tailscale's Synology page does not mention Funnel or Serve.
- Whether the Tailscale container needs kernel networking (`/dev/net/tun`, `NET_ADMIN`) on DSM or can run in userspace mode for this use.
- Whether Claude completes its connection and authentication through a Funnel address.

## Target layout

Two services in one Compose project, on a private network. Only the tunnel container talks to the outside.

```yaml
# DRAFT — untested. Validate every key against current documentation.
services:
  mcp-zotero:
    image: mcp-zotero:local        # make image CONNECTOR=zotero
    restart: unless-stopped
    read_only: true
    user: "10001:10001"
    cap_drop: [ALL]
    security_opt: ["no-new-privileges:true"]
    env_file: .env                 # on the NAS only, never committed
    networks: [internal]
    # no ports published, no volumes from NAS shares

  tunnel:
    image: tailscale/tailscale:<pinned-version>
    restart: unless-stopped
    hostname: mcp-zotero
    environment:
      - TS_AUTHKEY=<from a file on the NAS>
      - TS_STATE_DIR=/var/lib/tailscale
      - TS_SERVE_CONFIG=/config/serve.json
    volumes:
      - tunnel-state:/var/lib/tailscale
      - ./serve.json:/config/serve.json:ro
    networks: [internal]

networks:
  internal: {}
volumes:
  tunnel-state: {}
```

`serve.json` proxies HTTPS 443 to `http://mcp-zotero:<PORT>` and sets `AllowFunnel` to `true` for that hostname. Write it from the current Tailscale documentation, not from this sketch.

## Steps to validate

1. **Prerequisites on the NAS.** DSM version, Container Manager installed, free space on the volume, a dedicated folder for this project that contains only the Compose file, `serve.json` and `.env`.
2. **Dummy first.** Deploy the server with only `zotero_status` and a fake Zotero key. Confirm the public URL answers and refuses requests without the token.
3. **Connect Claude** to the dummy: add a custom connector with the public URL ending in `/mcp`, choose the authentication mode, confirm the tool is listed and callable.
4. **Real key.** Create a Zotero API key with library read access only, put it in `.env` on the NAS, restart.
5. **Record** in `CHANGELOG.md` what worked, what did not, and the exact versions.

## Operations

- Update: rebuild the image from a tagged commit, restart the project.
- Rotate the auth token or the Zotero key: change `.env`, restart; for the auth token, remove and re-add the connector in Claude, since authentication settings cannot be edited there.
- Stop exposure immediately: stop the tunnel container.
- Logs: Container Manager's log view; they contain no library content at the default level.

## Observability gate (ADR-0013)

Unvalidated, to be completed by the deployment Story.

1. The container needs outbound access to the OTLP entry point of the collector, with its credential provided as a secret file on the NAS. How the NAS reaches the collector (authenticated public entry point or private network) is an open decision.
2. Start the container. If the collector does not accept the `server_started` event, the container exits: read its last stdout lines, fix, restart.
3. In Grafana, find `server_started` for this service with the build SHA just deployed. Only then add or keep the connector in Claude.
4. After the smoke calls, find the matching `tool_completed` events. Record the build SHA and the time of the check as evidence for the Story transition.
