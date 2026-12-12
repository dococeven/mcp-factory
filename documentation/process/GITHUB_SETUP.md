# GitHub repository setup (owner, once)

These settings cannot be committed; they are the second Story of the first Epic.

1. **Branch protection / ruleset on `main`**: require a pull request, require status checks (`guardrails`, `repo-hygiene`, `qa`), require linear history, block force pushes and deletions.
2. **Merge options**: allow squash merge only; delete head branches automatically.
3. **Actions**: allow only actions pinned by SHA if the option is available; default `GITHUB_TOKEN` permissions read-only; do not allow Actions to create or approve pull requests.
4. **Security**: enable secret scanning and push protection, Dependabot alerts (alerts only, no automatic PR merges), private vulnerability reporting.
5. **Labels**: `docs`, `chore`, `trivial`, `guardrails-waiver`. Story states live in OpenProject, not in labels.
6. **CodeRabbit**: install the GitHub app on this repository only.
7. **Variables**: `GUARDRAILS_KILL_SWITCH` unset (set to `1` only to disable the guardrails in an emergency).
8. **Secrets**: none, ever. No tracker key, no collector credential, no LLM key (ADR-0011). If one seems necessary, stop and write an ADR first.
9. **Issues and PRs are public**: identifiers only. If a tracker address is posted by mistake, edit the text and delete the edit history entry (the revision menu of the comment), then treat the address as disclosed.
10. **Local wiring**: `.governance.mk`, `.forbidden-strings`, `make hooks` (see `GOVERNANCE_TOOLING.md`).
