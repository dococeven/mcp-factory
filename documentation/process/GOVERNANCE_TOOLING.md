# Governance tooling: OpenProject and the expert committee

Applies ADR-0011 and ADR-0012. This repository is public; the tracker and the review tooling are private. This page says how the two are connected without leaking anything.

## Model

```
this repository (public)                 owner's machine                      private
┌──────────────────────────┐   make op-* / committee-*   ┌───────────────────────────┐   HTTPS   ┌─────────────┐
│ identifiers only:        │ ──────────────────────────▶ │ governance checkout        │ ────────▶ │ OpenProject │
│  Story id, wp#<n>,       │   (.governance.mk, ignored) │  scripts, prompts, .env    │           └─────────────┘
│  committee session id    │                             │  session records           │ ────────▶ LLM providers
└──────────────────────────┘                             └───────────────────────────┘
        GitHub Actions: no secret, never contacts the tracker
```

## What may appear in this repository

| Allowed | Never |
|---|---|
| Story id `CVN-N<nnn>-E<letters>-S<nn>` | The tracker's address, in any form, including in error output |
| Work package number `wp#<n>` | API keys, tokens, `.env` content |
| Committee session id (8 hex characters), verdict, blockers | Session JSON files, expert prompts, retrieved knowledge |
| Meeting number `meeting#<n>` | Links or screenshots of the tracker |

## Local setup (owner, once per machine)

1. Have a checkout of the private governance repository with its own environment and its own `.env` (the tooling loads `.env` from its own repository root, not from the current directory).
2. In this repository, create `.governance.mk` (git-ignored) with two lines giving the absolute path of that checkout and of its Python interpreter:

   ```make
   GOVERNANCE_HOME := <absolute path of the governance checkout>
   GOVERNANCE_PYTHON := <absolute path of its python>
   ```

3. Create `.forbidden-strings` (git-ignored), one string per line: the tracker's host name, the collector's and Grafana's host names, the tailnet name, the NAS host name, account identifiers such as the Zotero user ID. Run `make hooks`. The pre-commit hook then refuses any commit that contains one of them.
4. Never put the tracker's key in this repository's `.env`, in the shell profile, or in GitHub settings.

## Make targets

All targets fail with a clear message if `.governance.mk` is missing.

| Target | Does | Required variables |
|---|---|---|
| `make op-create-story` | Creates the Story (tracker + GitHub issue in this repository) | `CVN_ID`, `PARENT`, `TITLE`, optional `BODY_FILE` |
| `make op-transition` | Moves one Story to a state, with verdict and evidence | `WP`, `TO`, `VERDICT`, `EVIDENCE`, optional `CVN_ID` |
| `make op-transition-dry` | Same, prints the plan, writes nothing | same |
| `make committee` | Runs a committee session on a dossier | `ARTIFACT`, `QUESTION`, `TYPE` (`plan_review` or `pr_review`), `ISSUE` |
| `make committee-meeting` | Logs a session as a closed meeting linked to the Story | `SESSION` (path relative to the governance checkout), `WP` |
| `make obs-check` | Emits a probe event over OTLP and reads it back from Loki **through Grafana**; non-zero exit stops any skill (ADR-0013) | none (optional `CONNECTOR`, default `factory`) |

Output of these targets is filtered by `scripts/gov.sh`: the governance checkout path is shown as `<governance>`, and any line containing a string listed in `.forbidden-strings` is masked before it reaches the terminal, so that it cannot be copied by the coding agent into a commit, a pull request or an issue.

### `make obs-check` exit codes

The probe emits exactly one `event=obs_check_passed` or `event=obs_check_failed` line and exits. Each break in the chain gets its own code, so a skill that stops says *where* the chain is broken rather than only that it is:

| Code | `stage=` | Meaning |
|---|---|---|
| 0 | — | Exported, and found in Loki through Grafana **by its labels** |
| 1 | — | Unexpected error, reported without a traceback |
| 2 | — | Usage or configuration error; the offending variable is named, never its value |
| 3 | `export` | Export to the collector failed (refused, timed out, TLS) |
| 4 | `read` | Grafana or Loki could not be queried (unreachable, 401/403, data source missing) |
| 5 | `labels` | Found, but only by content: the collector no longer promotes `event` and the service name (ADR-0013 invariant 6) |
| 6 | `delivery` | Exported, never found within the timeout |

Codes 5 and 6 are deliberately distinct: the probe runs one content-only query before giving up, so a broken label-promotion rule is not reported as a lost event.

There is no `--skip`, `--force`, `--dry-run` or warn-only mode: ADR-0013 admits no run without the chain, and ADR-0007 admits no silent fallback.

No output of the probe contains an address, a credential, a data source UID or a traceback. The `gov.sh` masking described above is a second line of defence, not the first.

## Rules for the coding agent

- Run governance targets only inside the `create-story`, `story-advance` and `committee-review` skills, which are user-invoked and ask for the owner's approval before any write.
- Never read, print or copy anything from the governance checkout other than the verdict fields of a session.
- Evidence strings contain PR numbers, commit SHAs, session ids and meeting numbers. No addresses.

## Threats considered

| Threat | Control |
|---|---|
| A workflow change or a fork pull request exfiltrates the tracker key | No secret exists in this repository's GitHub settings; no workflow contacts the tracker |
| The address leaks through a commit, PR body or pasted log | Identifiers-only rule, output masking, `forbidden-strings` hook, CodeRabbit instruction |
| The coding agent reads the key | Key lives outside this working tree; `.claude/settings.json` denies reading `.governance.mk`, `.env` and `.forbidden-strings` |
| A dossier sent to an LLM provider contains private data | Dossiers are public documents by construction (ADR-0012, invariant 4) |
| Private prompts or reference material become public | Session records stay in the governance checkout and in the tracker |
| The key is stolen from the owner's machine | Dedicated tracker account limited to this project, not an administrator account; key rotated on suspicion |

The tracker's address is not a strong secret: a public host name can be found by other means. The controls that matter are on the tracker itself (see below). Not advertising the address here is a precaution, not the protection.

## Tracker-side checklist (owner)

- A separate project `mcp-factory`, one Epic per connector, with the same Story type, statuses and workflow as the other projects.
- A dedicated non-administrator account, member of that project only, used for the API key of this project's tooling.
- Authentication required for every page and for the API; no public project; self-registration disabled; two-factor authentication on human accounts.
- Custom field holding the GitHub issue link filled for each Story.

## What the governance repository must provide

Tracked as Stories in the governance repository, not here.

- Tracker project and Kubernetes namespace passed as parameters (already the case).
- Committee project context selectable per project, with an mcp-factory context, and a security expert on the panel.
- `create_story.py` accepting this repository through `--gh-repo` (already the case).
- `obs_check.py`: end-to-end probe of the observability chain for a given service name, exit code non-zero on any break. **Delivered** — `make obs-check` runs it, and its codes are in the table above. It exits 2 until the governance checkout's own `.env` carries the OTLP and Grafana settings it reads, so the skills still stop: that is the intended behaviour of ADR-0013, now for want of configuration rather than for want of the script.
- An OTLP entry point with authentication, and the collector rule that promotes `event` and the service name to Loki labels. It must be reachable from the deployment machine **and from the owner's machine**, which is where the probe runs; an in-cluster-only address leaves `make obs-check` unable to pass. This is what now blocks the target.
