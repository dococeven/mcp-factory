"""Decides whether tools may run, from the confirmed exports only (ADR-0013)."""

from collections.abc import Callable

from core.observability.exporter import ExportOutcome

# Monotonic, in seconds: a change of the system time must not move the gate.
type Clock = Callable[[], float]

STARTUP_EVENT = "server_started"


class Gate:
    """Closed until the export of `server_started` is confirmed, then open while exports are recent.

    Used from the event loop only.
    """

    def __init__(self, grace_s: float, now: Clock) -> None:
        self._grace_s = grace_s
        self._now = now
        self._last_confirmed_at = now()
        self._startup_confirmed = False

    @property
    def startup_confirmed(self) -> bool:
        return self._startup_confirmed

    def record(self, outcome: ExportOutcome) -> None:
        if not outcome.confirmed:
            return
        self._last_confirmed_at = self._now()
        if STARTUP_EVENT in outcome.event_names:
            self._startup_confirmed = True

    def silent_for_s(self) -> float:
        return self._now() - self._last_confirmed_at

    def is_open(self) -> bool:
        return self._startup_confirmed and self.silent_for_s() < self._grace_s
