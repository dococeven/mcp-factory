import sys
from pathlib import Path


def test_runs_on_the_pinned_python() -> None:
    pinned = (Path(__file__).parent.parent / ".python-version").read_text().strip()
    assert ".".join(str(part) for part in sys.version_info[:3]) == pinned
