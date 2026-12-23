"""The obs-check probe checker (ADR-0013).

Stub commands stand for the private tooling's ``GOV_OBS_CHECK``.
"""

from __future__ import annotations

import contextlib
import io
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from scripts import gov_probe

ROOT = Path(__file__).resolve().parents[2]
STALE_ID = "0b6f8f9e-4c1a-4d3e-9a63-2f1c7d5e8b10"

STUB = '''import sys, time
args = sys.argv[1:]
probe_id = args[args.index("--probe-id") + 1] if "--probe-id" in args else "none"
mode = "{mode}"
if mode == "echo":
    print("event=governance_probe result=found probe_id=" + probe_id); sys.exit(0)
if mode == "chatty":
    print("querying https://loki.example.invalid/api with payload {{x}}")
    print("event=governance_probe result=found probe_id=" + probe_id)
    print("debug: secret-looking-noise", file=sys.stderr); sys.exit(0)
if mode == "other":
    print("event=governance_probe result=found probe_id={stale}"); sys.exit(0)
if mode == "malformed":
    print("event=governance_probe result=found probe_id=not-a-uuid"); sys.exit(0)
if mode == "silent":
    sys.exit(0)
if mode == "notfound":
    print("event=governance_probe result=not_found probe_id=" + probe_id); sys.exit(1)
if mode == "echo_nonzero":
    print("event=governance_probe result=found probe_id=" + probe_id); sys.exit(3)
if mode == "hang":
    time.sleep(30)
'''


class ProbeTest(unittest.TestCase):
    def setUp(self) -> None:
        self.dir = Path(tempfile.mkdtemp())

    def tearDown(self) -> None:
        shutil.rmtree(self.dir)

    def command(self, mode: str) -> list[str]:
        path = self.dir / f"{mode}.py"
        path.write_text(STUB.format(mode=mode, stale=STALE_ID), encoding="utf-8")
        return [sys.executable, str(path)]

    def probe(self, mode: str, timeout: float = 10) -> tuple[int, str]:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()) as err:
            code = gov_probe.probe(self.command(mode), timeout)
        return code, err.getvalue()

    def test_expected_id_found_passes(self) -> None:
        self.assertEqual(self.probe("echo")[0], 0)

    def test_refusals(self) -> None:
        cases = {
            "other": "probe_not_confirmed",      # T19: valid but different id (a replayed old success)
            "malformed": "probe_not_confirmed",
            "silent": "probe_not_confirmed",     # exit 0 without a probe line
            "notfound": "probe_failed_exit_1",
            "echo_nonzero": "probe_failed_exit_3",
        }
        for mode, reason in cases.items():
            with self.subTest(mode=mode):
                code, err = self.probe(mode)
                self.assertEqual(code, 2)
                self.assertIn(f"event=gov_refused capability=obs-check reason={reason}", err)

    def test_m3_only_event_lines_are_forwarded(self) -> None:
        with contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO()) as err:
            code = gov_probe.probe(self.command("chatty"), 10)
        self.assertEqual(code, 0)
        self.assertNotIn("example.invalid", out.getvalue())
        self.assertNotIn("noise", err.getvalue())
        self.assertIn("event=governance_probe result=found", out.getvalue())

    def test_t20_outer_timeout(self) -> None:
        code, err = self.probe("hang", timeout=1)
        self.assertEqual(code, 2)
        self.assertIn("reason=timeout", err)

    def test_ids_are_unique(self) -> None:
        seen = set()
        for _ in range(3):
            with contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(gov_probe.probe(self.command("echo"), 10), 0)
            seen.add(out.getvalue().strip().split("probe_id=")[-1])
        self.assertEqual(len(seen), 3)


@unittest.skipUnless(shutil.which("bash"), "bash not installed")
class GovShTest(unittest.TestCase):
    """gov.sh routes obs-check through the probe checker."""

    def test_gov_sh_obs_check(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            for mode, expected in (("echo", 0), ("silent", 2)):
                stub = Path(tmp) / f"{mode}.py"
                stub.write_text(STUB.format(mode=mode, stale=STALE_ID), encoding="utf-8")
                env = {**os.environ, "GOV_DIR": tmp, "GOV_OBS_CHECK": f"{sys.executable} {stub}",
                       "PYENV_VERSION": os.environ.get("PYENV_VERSION", "")}
                if not env["PYENV_VERSION"]:
                    env.pop("PYENV_VERSION")
                proc = subprocess.run(["bash", str(ROOT / "scripts/gov.sh"), "obs-check"], env=env,
                                      capture_output=True, text=True)
                with self.subTest(mode=mode):
                    self.assertEqual(proc.returncode, expected, proc.stdout + proc.stderr)


if __name__ == "__main__":
    unittest.main()
