import subprocess
import sys

import pytest

from connectors.main import main


@pytest.mark.parametrize("name", [None, "", "unknown", "Dummy"])
def test_refuses_a_missing_or_unknown_connector(
    name: str | None, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.delenv("CONNECTOR", raising=False)
    if name is not None:
        monkeypatch.setenv("CONNECTOR", name)
    assert main() == 1
    assert capsys.readouterr().out == "event=server_start_refused reason=CONNECTOR_missing_or_unknown\n"


def test_runs_the_named_connector(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CONNECTOR", "dummy")
    monkeypatch.setattr(
        "connectors.main.run_connector", lambda connector: 7 if connector.name == "dummy" else 0
    )
    assert main() == 7


def test_loads_no_connector_before_one_is_chosen() -> None:
    code = "import sys, connectors.main; print([m for m in sys.modules if m.startswith('connectors.')])"
    done = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True)  # noqa: S603
    assert "dummy" not in done.stdout
    assert "connectors.registry" in done.stdout
