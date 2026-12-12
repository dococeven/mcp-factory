# Skill authoring standard

Project skills live in `.claude/skills/<name>/SKILL.md`. Template: `documentation/templates/TEMPLATE_skill.md`.

1. **One job per skill.** A skill encodes a procedure that has gone wrong before; say which mistake it prevents ("Gotchas it encodes").
2. **Frontmatter is explicit**: `description` (what it does and when to use it), `argument-hint`, `arguments`, `allowed-tools`.
3. **Side effects are user-invoked.** Any skill that commits, pushes, comments or creates issues sets `disable-model-invocation: true`.
4. **Least privilege.** `allowed-tools` lists exact commands. No skill is granted `gh pr merge`, force-push, `reset`, `npm publish` or anything that deletes.
5. **Halt and surface.** A failing step stops the skill with a report; no step is skipped silently (ADR-0007).
6. **Bounded loops.** Any wait or retry has a stated limit and a hand-over to the owner.
7. **Stops before the owner's decisions.** Merging, deploying, closing a Story and changing an ADR are the owner's.
8. **Validated against current Claude Code documentation** before first use; note the date and version checked in a comment under the frontmatter.
9. **Observable.** Step 0 of every skill is `make obs-check`; the skill stops if the chain is broken (ADR-0013).
10. **Public-safe.** A skill reports identifiers only and never copies addresses or private content into commits, issues or PRs (ADR-0011).
11. **Reviewed like code.** A new or changed skill goes through a PR.
