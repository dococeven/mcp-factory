"""Fails unless Python, uv and every declared dependency are pinned to one exact version.

ADR-0000 (invariant 3) and ADR-0006 (invariant 1). Standard library only.
"""

from __future__ import annotations

import re
import sys
import tomllib
from pathlib import Path

EXACT_REQUIREMENT = re.compile(r"[A-Za-z0-9._-]+(\[[A-Za-z0-9._,-]+\])?==\d+(\.\w+)*(\s*;.+)?")
EXACT_VERSION = re.compile(r"==\d+\.\d+\.\d+")


def problems(pyproject: str, python_version: str) -> list[str]:
    data = tomllib.loads(pyproject)
    project = data.get("project", {})
    uv = data.get("tool", {}).get("uv", {})
    lists = {"project.dependencies": project.get("dependencies", [])}
    for name, items in project.get("optional-dependencies", {}).items():
        lists[f"project.optional-dependencies.{name}"] = items
    for name, items in data.get("dependency-groups", {}).items():
        lists[f"dependency-groups.{name}"] = items
    lists["tool.uv.constraint-dependencies"] = uv.get("constraint-dependencies", [])
    lists["tool.uv.override-dependencies"] = uv.get("override-dependencies", [])

    found = [
        f"{where}: {item!r} is not pinned to an exact version"
        for where, items in lists.items()
        for item in items
        if not (isinstance(item, str) and EXACT_REQUIREMENT.fullmatch(item))
    ]
    if project.get("requires-python") != f"=={python_version.strip()}":
        found.append("project.requires-python must be '==' followed by the version of .python-version")
    if not EXACT_VERSION.fullmatch(str(uv.get("required-version"))):
        found.append("tool.uv.required-version must be an exact version")
    if uv.get("no-build") is not True:
        found.append("tool.uv.no-build must be true")
    return found


def main() -> int:
    root = Path(__file__).resolve().parent.parent
    found = problems((root / "pyproject.toml").read_text(), (root / ".python-version").read_text())
    for problem in found:
        print(f"::error::{problem} (ADR-0006)")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
