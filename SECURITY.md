# Security notes

## Threat model, briefly

The server sits behind a public HTTPS address. Anyone who learns the address can send it requests. What it protects: a Zotero API key and, through it, the owner's library.

| Threat | Mitigation |
|---|---|
| Unauthenticated access to the MCP endpoint | Authentication is mandatory; the server refuses to start without it. Constant-time token comparison; 401 with no detail. |
| Leaked Zotero key | Key read from the environment or a secret file, never logged or returned. Start with a read-only key. Separate key for write access later. |
| Secret committed to the public repository | `.env` ignored; secret scanning before each commit and in CI; only fake values in examples. |
| Compromised dependency or build pipeline | Minimal, pinned dependencies; lockfile; install scripts disabled where possible; no publishing workflow; Actions pinned by commit SHA; images pinned by version. |
| Container escape or lateral access to NAS data | Non-root user, read-only filesystem, all capabilities dropped, no NAS share mounted, no published port. |
| Prompt injection through library content | Tool results are data. Lot 1 is read-only, so injected text cannot change the library. Lot 2 tools must stay narrow and never delete. |
| Abuse or runaway loops | Body size limit, per-client rate limit, Zotero concurrency cap, upstream timeouts. |

## Rules for contributors, human or AI

- Never paste a real key, token, hostname or user ID into an issue, a commit, a test or a log sample.
- A change that touches authentication, configuration loading or logging needs tests that prove secrets are not exposed.
- Report a vulnerability privately to the repository owner rather than in a public issue.

## Before the first real deployment

- [ ] Secret scan passes on the full history.
- [ ] The server fails to start with no auth mode, with a short token, and with no Zotero key.
- [ ] The Zotero key in use has no write permission.
- [ ] The public URL returns 401 without credentials for every path except the metadata the protocol requires.
- [ ] The container has no access to NAS shared folders.
