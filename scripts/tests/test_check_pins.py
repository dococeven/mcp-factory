"""The exact-version check (ADR-0000, ADR-0006)."""

from __future__ import annotations

import unittest

from scripts.check_pins import main, problems

GOOD = """
[project]
requires-python = "==3.14.11"
dependencies = ["mcp==2.4.1", "pyjwt[crypto]==2.15.1"]
[dependency-groups]
dev = ["ruff==0.17.8"]
[tool.uv]
required-version = "==0.14.0"
no-build = true
"""


class CheckPinsTest(unittest.TestCase):
    def test_exact_versions_pass(self) -> None:
        self.assertEqual(problems(GOOD, "3.14.11\n"), [])

    def test_the_repository_passes(self) -> None:
        self.assertEqual(main(), 0)

    def test_each_departure_is_reported_once(self) -> None:
        for old, new in (
            ("mcp==2.4.1", "mcp>=2.4.1"),
            ("mcp==2.4.1", "mcp~=2.4"),
            ("mcp==2.4.1", "mcp==2.*"),
            ("mcp==2.4.1", "mcp"),
            ("mcp==2.4.1", "mcp @ https://example.com/mcp.whl"),
            ("mcp==2.4.1", "mcp==2.4.1,<3"),
            ("ruff==0.17.8", "ruff>0.17"),
            ('dev = ["ruff==0.17.8"]', 'dev = [{include-group = "x"}]'),
            ('"==3.14.11"', '">=3.14"'),
            ('"==0.14.0"', '">=0.14"'),
            ("no-build = true", "no-build = false"),
        ):
            with self.subTest(new=new):
                self.assertEqual(len(problems(GOOD.replace(old, new), "3.14.11")), 1)

    def test_python_version_must_agree(self) -> None:
        self.assertEqual(len(problems(GOOD, "3.14.10")), 1)


if __name__ == "__main__":
    unittest.main()
