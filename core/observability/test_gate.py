import time

import pytest

from core.observability.exporter import ExportOutcome
from core.observability.gate import STARTUP_EVENT, Gate
from core.server.start import StartOptions
from core.testing.harness import ManualClock


def outcome(*names: str, confirmed: bool = True) -> ExportOutcome:
    return ExportOutcome(confirmed=confirmed, event_names=frozenset(names))


def test_only_the_confirmation_of_server_started_opens_it() -> None:
    gate = Gate(30, ManualClock())
    for refused in (outcome("other"), outcome(STARTUP_EVENT, confirmed=False), outcome("other")):
        gate.record(refused)
        assert not gate.is_open()
    gate.record(outcome(STARTUP_EVENT, "other"))
    assert gate.is_open()


def test_closes_after_the_grace_period_and_reopens_on_a_confirmed_export() -> None:
    clock = ManualClock()
    gate = Gate(30, clock)
    gate.record(outcome(STARTUP_EVENT))
    clock.advance(29.9)
    assert gate.is_open()
    clock.advance(0.1)
    assert not gate.is_open()
    gate.record(outcome("export_heartbeat", confirmed=False))
    assert not gate.is_open()
    gate.record(outcome("export_heartbeat"))
    assert gate.is_open()


def test_the_system_clock_does_not_move_it(monkeypatch: pytest.MonkeyPatch) -> None:
    now = StartOptions(env={}, write_line=lambda _: None).now
    gate = Gate(30, now)
    gate.record(outcome(STARTUP_EVENT))
    for wrong in (0.0, 9e9):
        monkeypatch.setattr(time, "time", lambda wrong=wrong: wrong)
        assert gate.is_open()
        assert gate.silent_for_s() < 5
