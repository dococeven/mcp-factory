"""Guardrails G1–G6 (scripts/guardrails/check.sh), cases 1–18 of the S02 plan dossier.

Each case builds a throw-away git repository, commits a base and a PR head, and runs the script
with the pull_request inputs. Standard library only; run directly by CI
(`python3 scripts/tests/test_guardrails.py`) and locally by `make script-tests`.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CHECK = ROOT / "scripts" / "guardrails" / "check.sh"
STORY = "CVN-N016-EA-S02"
TITLE = f"feat({STORY}): guardrails"
DOSSIER = f"documentation/reviews/2026-12-24-{STORY}-guardrails-plan.md"
OTHER_DOSSIER = "documentation/reviews/2026-12-24-CVN-N016-EA-S03-other-plan.md"
PASSED = "**Verdict**: `PASSED` · **Date**: 2026-12-24 · **Committee session**: `66f4efb3` · **Meeting**: None"
GIT_ENV = {
    "GIT_AUTHOR_NAME": "t",
    "GIT_AUTHOR_EMAIL": "t@example.invalid",
    "GIT_COMMITTER_NAME": "t",
    "GIT_COMMITTER_EMAIL": "t@example.invalid",
    "GIT_CONFIG_GLOBAL": os.devnull,
    "GIT_CONFIG_NOSYSTEM": "1",
}


def dossier(verdict: str = PASSED, extra: str = "", story: str = f"**Story**: `{STORY}` · **wp**: `wp#278`") -> str:
    return f"# Plan\n\n{story}\n\n## 1. Goal\n\n{extra}\n## Verdict\n\n{verdict}\n\n**Blockers**: none\n"


class Repo:
    """A repository with a base commit on main and PR commits on a branch."""

    def __init__(self) -> None:
        self.dir = Path(tempfile.mkdtemp(prefix="guardrails-"))
        self.git("init", "-q", "-b", "main")
        self.write({"README.md": "base\n", "deploy/chart/values.yaml": "a: 1\n"})
        self.base = self.commit("base")
        self.git("checkout", "-q", "-b", "pr")

    def git(self, *args: str) -> str:
        env = {**os.environ, **GIT_ENV}
        out = subprocess.run(["git", *args], cwd=self.dir, env=env, check=True, capture_output=True, text=True)
        return out.stdout.strip()

    def write(self, files: dict[str, str | None]) -> None:
        for name, content in files.items():
            path = self.dir / name
            if content is None:
                path.unlink()
                continue
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content)

    def commit(self, message: str, files: dict[str, str | None] | None = None) -> str:
        if files:
            self.write(files)
        self.git("add", "-A")
        self.git("commit", "-q", "--allow-empty", "-m", message)
        return self.git("rev-parse", "HEAD")

    def run(self, head: str, body: str = "", title: str = TITLE, labels: str = "", kill: str = "") -> tuple[int, str]:
        env = {
            "PATH": os.environ["PATH"],
            "BASE_SHA": self.base,
            "HEAD_SHA": head,
            "PR_TITLE": title,
            "PR_BODY": body,
            "PR_LABELS": labels,
            "KILL_SWITCH": kill,
            **GIT_ENV,
        }
        out = subprocess.run(["bash", str(CHECK)], cwd=self.dir, env=env, capture_output=True, text=True)
        return out.returncode, out.stdout + out.stderr

    def close(self) -> None:
        shutil.rmtree(self.dir, ignore_errors=True)


def session(head: str, sid: str = "1a2b3c4d", bold: bool = False) -> str:
    label = "**Committee session**" if bold else "Committee session"
    return f"{label}: `{sid}` (reviewed at {head})"


class GuardrailsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.repo = Repo()
        self.addCleanup(self.repo.close)

    def assertResult(self, outcome: tuple[int, str], result: str, failed: str = "none") -> None:
        code, out = outcome
        self.assertIn(f"event=guardrails result={result} failed={failed}", out, out)
        self.assertEqual(code, 1 if result == "fail" else 0, out)

    def sensitive_head(self, body_dossier: bool = True) -> str:
        files = {"deploy/chart/values.yaml": "a: 2\n"}
        if body_dossier:
            files[DOSSIER] = dossier()
        return self.repo.commit("change", files)

    # 1
    def test_docs_only_change_needs_no_dossier_nor_session(self) -> None:
        head = self.repo.commit("docs", {"documentation/x.md": "x\n"})
        self.assertResult(self.repo.run(head, title="docs: x", labels="docs"), "pass")

    # 2
    def test_deploy_change_without_dossier_fails_g3(self) -> None:
        head = self.repo.commit("c", {"deploy/chart/values.yaml": "a: 2\n"})
        self.assertResult(self.repo.run(head, body=session(head)), "fail", "G3")

    def test_large_inputs_do_not_skip_a_guard(self) -> None:
        # More than a 64 KiB pipe buffer of changed paths, with an early match (no SIGPIPE skip).
        files = {f"deploy/chart/{'x' * 60}-{i:04d}.yaml": "a\n" for i in range(1500)}
        head = self.repo.commit("many", files)
        self.assertResult(self.repo.run(head, body=session(head)), "fail", "G3")
        link = "https://" + "tracker.example.invalid" + "/work_" + "packages/1"
        # Above the pipe buffer, below Linux's 128 KiB limit for one environment variable.
        body = link + "\n" + "y\n" * 50_000
        self.assertResult(self.repo.run(head, body=body), "fail", "G3,G5,G6")

    # 3
    def test_rename_out_of_deploy_and_deletion_are_gated(self) -> None:
        self.repo.git("mv", "deploy/chart/values.yaml", "elsewhere.yaml")
        renamed = self.repo.commit("rename")
        self.assertResult(self.repo.run(renamed), "fail", "G3,G5")
        repo = Repo()
        self.addCleanup(repo.close)
        deleted = repo.commit("delete", {"deploy/chart/values.yaml": None})
        self.assertResult(repo.run(deleted), "fail", "G3,G5")
        for name in ("deploy/é.yaml", 'deploy/a"b.yaml', "deploy/a\\b.yaml"):
            with self.subTest(name=name):
                other = Repo()
                self.addCleanup(other.close)
                head = other.commit("odd name", {name: "a\n"})
                self.assertResult(other.run(head), "fail", "G3,G5")

    def test_newline_in_a_file_name_is_one_path(self) -> None:
        head = self.repo.commit("c", {"docs/notes\nDockerfile": "x\n"})
        self.assertResult(self.repo.run(head), "pass")
        head = self.repo.commit("c", {"deploy/a\nb.yaml": "x\n"})
        self.assertResult(self.repo.run(head), "fail", "G3,G5")

    # 4: all of core/ is code (G3) and sensitive (G5, ADR-0012); names that only look alike are neither.
    def test_look_alike_paths(self) -> None:
        for path, failed in (
            ("deployment/x", "none"),
            ("corex/auth/x.py", "none"),
            ("core/auth/x.py", "G3,G5"),
            ("core/authx/x.py", "G3,G5"),
            ("core/index.py", "G3,G5"),
            ("compose/prod.yml", "G3,G5"),
            ("connectors/zotero/x.py", "G3"),
        ):
            with self.subTest(path=path):
                repo = Repo()
                self.addCleanup(repo.close)
                head = repo.commit("c", {path: "x\n"})
                self.assertResult(repo.run(head), "pass" if failed == "none" else "fail", failed)

    # 5
    def test_one_story_dossier_passed_with_session_passes_g3(self) -> None:
        head = self.sensitive_head()
        self.assertResult(self.repo.run(head, body=session(head)), "pass")

    # 6
    def test_missing_ambiguous_or_other_story_dossier_fails_g3(self) -> None:
        head = self.repo.commit("c", {"connectors/x.py": "x\n"})
        self.assertResult(self.repo.run(head), "fail", "G3")
        second = DOSSIER.replace("guardrails-plan", "second-plan")
        head = self.repo.commit("c", {DOSSIER: dossier(), second: dossier()})
        code, out = self.repo.run(head)
        self.assertResult((code, out), "fail", "G3")
        self.assertIn(f"expected exactly one plan dossier for {STORY} (in the diff or named in the body), found 2", out)
        repo = Repo()
        self.addCleanup(repo.close)
        head = repo.commit("c", {"connectors/x.py": "x\n", OTHER_DOSSIER: dossier()})
        code, out = repo.run(head)
        self.assertResult((code, out), "fail", "G3")
        self.assertIn("found 0", out)

    def test_dossier_header_must_name_the_story_once(self) -> None:
        other = "**Story**: `CVN-N016-EA-S01` · **wp**: `wp#277`"
        mine = f"**Story**: `{STORY}` · **wp**: `wp#278`"
        for story in (
            other,
            f"{mine}\n{other}",
            f"{other} · see {STORY}",
            f"**Story**: `{STORY}1`",
            f"<!-- {mine} -->",
            f"## 0. Late\n\n{mine}",
            "No Story line.",
        ):
            with self.subTest(story=story):
                head = self.repo.commit("c", {"connectors/x.py": story, DOSSIER: dossier(story=story)})
                code, out = self.repo.run(head)
                self.assertResult((code, out), "fail", "G3")
                self.assertIn("the header must have exactly one", out)

    def test_story_id_is_complete_and_unambiguous(self) -> None:
        head = self.repo.commit("c", {"documentation/x.md": "x\n"})
        field = "- **Story**: `{}` · `wp#1`\n\nFollows CVN-N016-EA-S01."
        for title, body, failed in (
            ("feat: x", "", "G2"),
            ("feat: x", "CVN-N016-S02", "G2"),
            ("feat: x", "CVN-N016-EA-S01 and CVN-N016-EA-S02", "G2"),
            (TITLE, field.format("CVN-N016-EA-S03"), "G2"),
            (TITLE, field.format(STORY), "none"),
            ("feat: x", field.format(STORY), "none"),
            ("feat: x", f"Part of {STORY}.", "none"),
        ):
            with self.subTest(title=title, body=body):
                result = "pass" if failed == "none" else "fail"
                self.assertResult(self.repo.run(head, title=title, body=body), result, failed)

    def assertDossierRejected(self, verdict: str, extra: str = "") -> None:
        head = self.repo.commit("c", {"connectors/x.py": verdict, DOSSIER: dossier(verdict, extra)})
        self.assertResult(self.repo.run(head), "fail", "G3")

    # 7
    def test_unfilled_or_negative_verdicts_fail_g3(self) -> None:
        for verdict in (
            "**Verdict**: `PASSED | REJECTED` · **Date**: YYYY-MM-DD · **Committee session**: `66f4efb3`",
            "**Verdict**: PASSED | REJECTED · **Committee session**: `66f4efb3`",
            "**Verdict**: `REJECTED` · **Committee session**: `66f4efb3`",
            "**Verdict**: NOT PASSED · **Committee session**: `66f4efb3`",
            "**Verdict**: `PASSED` · **Date**: 2026-12-24 · **Committee session**: `<8 hex>`",
        ):
            with self.subTest(verdict=verdict):
                self.assertDossierRejected(verdict)

    # 8
    def test_malformed_ids_split_or_duplicate_verdict_lines_fail_g3(self) -> None:
        for sid in ("66F4EFB3", "66f4efb", "66f4efb3a"):
            with self.subTest(sid=sid):
                self.assertDossierRejected(f"**Verdict**: `PASSED` · **Committee session**: `{sid}`")
        with self.subTest(case="split"):
            self.assertDossierRejected("**Verdict**: `PASSED`\n\n**Committee session**: `66f4efb3`")
        with self.subTest(case="two verdict lines"):
            self.assertDossierRejected(PASSED, extra="**Verdict**: `REJECTED` · **Committee session**: `00000000`\n")

    # 9
    def test_verdict_only_in_comment_or_code_block_fails_g3(self) -> None:
        self.assertDossierRejected("<!--\n" + PASSED + "\n-->")
        self.assertDossierRejected("```\n" + PASSED + "\n```")

    def test_nested_fences_keep_later_lines(self) -> None:
        for extra in ("~~~text\n```\n~~~\n", "````\n```\n````\n"):
            with self.subTest(extra=extra):
                head = self.repo.commit("c", {"connectors/x.py": extra, DOSSIER: dossier(extra=extra)})
                self.assertResult(self.repo.run(head), "pass")

    def test_fence_in_a_list_item_closes(self) -> None:
        head = self.sensitive_head()
        block = "- a\n  - b\n\n    ```\n    code\n    ```\n\n"
        self.assertResult(self.repo.run(head, body=block + session(head)), "pass")
        body = f"{session(head)}\n\n{block}{session(head, '5e6f7a8b')}"
        self.assertResult(self.repo.run(head, body=body), "fail", "G5")

    def test_ambiguous_text_never_hides_a_second_marker(self) -> None:
        head = self.sensitive_head()
        for text in (
            "The `<!--` marker",
            "<pre>\n</pre>",
            "<div>\n```\n```\n</div>",
            "- a\n  ```\n```\n```",
            "- a\n  ```\n  unclosed",
        ):
            with self.subTest(text=text):
                body = f"{session(head)}\n\n{text}\n\n{session(head, '5e6f7a8b')}"
                self.assertResult(self.repo.run(head, body=body), "fail", "G5")
                rejected = f"{PASSED}\n\n{text}\n\n{PASSED.replace('PASSED', 'REJECTED')}"
                changed = self.repo.commit("c", {DOSSIER: dossier(rejected)})
                self.assertResult(self.repo.run(changed, body=session(changed)), "fail", "G3")

    def test_backticks_or_indented_fences_never_reveal_a_hidden_marker(self) -> None:
        for prefix in ("Literal \\` <!--", "Lone ` <!--", "The `<!--` marker"):
            with self.subTest(prefix=prefix):
                self.assertDossierRejected(f"{prefix}\n{PASSED}\n-->")
        # Each text displays the verdict as code, in a comment or in inline code spanning lines.
        for text in (
            f"```\n    ```\n\n{PASSED}\n```",
            f"```\n\t```\n\n{PASSED}\n```",
            f"- a\n  ```\n```\n\n{PASSED}\n```",
            f" ```\n~~~\n  ```\n~~~\n\t~~~\n\n{PASSED}",
            f"```a`b\n```\n\n{PASSED}\n```",
            f"The `<!--` marker\n```\n-->\n\n{PASSED}\n```",
            f"a `\n{PASSED}\nb `",
            f"<PRE>\n\n{PASSED}\n</PRE>",
            f"<div>\n<!--\n\n` -->\n\n{PASSED}",
            f"- a\n  <!--\n` -->\n\n{PASSED}",
            f"<div>\n```\n<!--\n```\n\n{PASSED}\n-->",
        ):
            with self.subTest(text=text):
                self.assertDossierRejected(text)
        repo = Repo()
        self.addCleanup(repo.close)
        head = repo.commit("c", {"deploy/chart/values.yaml": "a: 2\n", DOSSIER: dossier()})
        for prefix in ("Literal \\` <!--", "Lone ` <!--"):
            with self.subTest(body=prefix):
                self.assertResult(repo.run(head, body=f"{prefix}\n{session(head)}\n-->"), "fail", "G5")
        for body in (
            f"```\n\t```\n\n{session(head)}\n```",
            f"<pre>\n    ```\n\n{session(head)}\n    ```\n</pre>",
        ):
            with self.subTest(body=body):
                self.assertResult(repo.run(head, body=body), "fail", "G5")

    # 10
    def test_sensitive_change_without_session_fails_g5(self) -> None:
        head = self.sensitive_head()
        self.assertResult(self.repo.run(head), "fail", "G5")

    # 11
    def test_valid_session_at_head_passes_g5(self) -> None:
        head = self.sensitive_head()
        for bold in (False, True):
            with self.subTest(bold=bold):
                self.assertResult(self.repo.run(head, body=f"- {session(head, bold=bold)}\r\n"), "pass")

    # 12
    def test_malformed_session_lines_fail_g5(self) -> None:
        head = self.sensitive_head()
        bodies = [session(head, sid) for sid in ("1A2B3C4D", "1a2b3c4", "1a2b3c4d5")]  # pragma: allowlist secret (test session ids)
        bodies += ["Committee session: `1a2b3c4d`", session(head[:12]), session(head.upper())]
        for body in bodies:
            with self.subTest(body=body):
                self.assertResult(self.repo.run(head, body=body), "fail", "G5")

    # 13
    def test_duplicate_hidden_or_template_session_fails_g5(self) -> None:
        head = self.sensitive_head()
        template = "- **Committee session**: `<8 hex>` (pr_review, required for sensitive paths; otherwise \"n/a\")"
        for body in (
            session(head) + "\n" + session(head, "5e6f7a8b"),
            "<!-- " + session(head) + " -->",
            template,
        ):
            with self.subTest(body=body):
                self.assertResult(self.repo.run(head, body=body), "fail", "G5")

    # 14
    def test_review_of_an_earlier_commit_is_stale(self) -> None:
        reviewed = self.sensitive_head()
        later = self.repo.commit("later", {"README.md": "later\n"})
        self.assertResult(self.repo.run(later, body=session(reviewed)), "fail", "G5")
        self.repo.git("checkout", "-q", "main")
        self.repo.commit("main moves", {"documentation/y.md": "y\n"})
        self.repo.git("checkout", "-q", "pr")
        self.repo.git("merge", "-q", "--no-edit", "main")
        merged = self.repo.git("rev-parse", "HEAD")
        code, out = self.repo.run(merged, body=session(reviewed))
        self.assertResult((code, out), "fail", "G5")
        self.assertIn("stale", out)

    # 15
    def test_body_edit_after_review_keeps_it_valid(self) -> None:
        head = self.sensitive_head()
        body = f"## Summary\n\nEdited after the review.\n\n{session(head)}\n"
        self.assertResult(self.repo.run(head, body=body), "pass")

    # 16
    def test_waiver_needs_a_reason_and_never_covers_g6(self) -> None:
        head = self.repo.commit("c", {"connectors/x.py": "x\n"})
        for body in ("no waiver section", "## Waiver\n\n<!-- why -->\n\n## Next\n"):
            with self.subTest(body=body):
                self.assertResult(self.repo.run(head, body=body, labels="guardrails-waiver"), "fail", "G3")
        link = "https://" + "tracker.example.invalid" + "/work_" + "packages/1"
        body = f"## Waiver\n\nreason\n\nsee {link}"
        self.assertResult(self.repo.run(head, body=body, labels="guardrails-waiver"), "fail", "G3,G6")

    def test_only_a_visible_exact_section_counts(self) -> None:
        head = self.repo.commit("c", {"pyproject.toml": "[project]\n", "connectors/x.py": "x\n", DOSSIER: dossier()})
        for title, labels, visible in (("Waiver", "guardrails-waiver", "waived"), ("Dependencies", "", "pass")):
            section = f"## {title}\n\npydantic 2.0.0: input schemas.\n"
            for body in (
                f"<!--\n{section}-->",
                f"```markdown\n{section}```",
                section.replace(title, f"{title} policy"),
                section.replace("## ", "### "),
                f"## {title}\n\n<!-- why -->\n",
            ):
                with self.subTest(body=body):
                    self.assertResult(self.repo.run(head, body=body, labels=labels), "fail", "G4")
            with self.subTest(visible=title):
                self.assertResult(self.repo.run(head, body=section, labels=labels), visible, "G4" if labels else "none")

    # 17
    def test_waiver_with_reason_passes_with_warning(self) -> None:
        head = self.repo.commit("c", {"connectors/x.py": "x\n"})
        code, out = self.repo.run(head, body="## Waiver\n\nOwner decision: hotfix.\n", labels="guardrails-waiver")
        self.assertResult((code, out), "waived", "G3")
        self.assertIn("::warning::guardrails waived", out)

    # 18
    def test_kill_switch(self) -> None:
        head = self.repo.commit("c", {"connectors/x.py": "x\n"})
        code, out = self.repo.run(head, title="bad title", kill="1")
        self.assertResult((code, out), "disabled")
        self.assertIn("::warning::guardrails disabled by kill switch", out)
        self.assertNotIn("G1=", out)
        self.assertResult(self.repo.run(head, title="bad title"), "fail", "G1,G2,G3")


if __name__ == "__main__":
    unittest.main()
