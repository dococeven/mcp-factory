# Changelog

## Unreleased

- Guardrails G3 and G5 treat `deploy/` as a code and security-sensitive path (ADR-0015, invariant 11); `CLAUDE.md` step 8 lists it for the committee `pr_review`.
- Guardrail G3 accepts only a filled verdict line, `PASSED` with the committee session id: a dossier whose verdict is still the template placeholder, or `PASSED` without a session, no longer passes.
- Guardrail G5 requires the session id right after the `Committee session` label, exactly 8 lower-case hex characters, as G3 does; any 8 hex characters later on the line no longer count.
- Project reframed as **mcp-factory** (ADR-0014): shared `core/`, one package and one container per connector; Zotero is the first Epic. ADR-0002, 0003 and 0005 generalised to all connectors; Zotero design moved to `documentation/connectors/zotero/design.md`; factory design added.
- Initial specification, security notes, draft Synology deployment and Claude Code prompts.
- Verified on 12 December 2026: Zotero Web API search, paging, formats, endpoints, full-text and rate-limit behaviour; Claude custom connector authentication options; Tailscale Funnel requirements; Container Manager's DSM requirement.
- OpenProject as orchestrator with identifiers-only rule (ADR-0011), expert committee reviews (ADR-0012), mandatory fail-closed observability chain (ADR-0013); governance Make targets with output masking, `forbidden-strings` hook, guardrails G5 and G6, skills `create-story`, `story-advance`, `committee-review`.
- Not yet verified: the governance targets against the real private tooling (tested with stand-in scripts only); how the NAS reaches the collector; OpenTelemetry package names and versions.
- Project governance added: ADR-0001 to ADR-0010, story workflow, templates, PR guardrails (G1–G4), CI hygiene checks, CodeRabbit and pre-commit configuration, Claude Code settings, hook and skills.
- Not yet verified: the Claude Code hook and skill frontmatter against current Claude Code documentation; the guardrail workflow on a real pull request.
- Not yet verified: Funnel from a container on DSM; annotation items in the Zotero API; the end-to-end connection from Claude.
