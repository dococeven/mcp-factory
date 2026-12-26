"""The only way to log: an OpenTelemetry record, mirrored on stdout as one line (ADR-0008)."""

import asyncio
import contextlib
import json
import logging
import re
import time
from collections import Counter
from collections.abc import Callable, Mapping, Sequence

from opentelemetry.logs import SeverityNumber

from core.observability.exporter import EXPORTING, Pipeline

type FieldValue = str | int | float | bool
type Fields = Mapping[str, FieldValue]
type WriteLine = Callable[[str], None]

REDACTED = "[redacted]"
_SENSITIVE_NAME = re.compile(r"password|secret|token|key|credential", re.IGNORECASE)
_PLAIN_WORD = re.compile(r"[\w.:/\[\]-]+", re.ASCII)


def redact(fields: Fields, secrets: Sequence[str]) -> dict[str, FieldValue]:
    """Redacts by attribute name (ADR-0013, invariant 7) and by value."""
    return {
        name: REDACTED
        if _SENSITIVE_NAME.search(name) or any(secret in str(value) for secret in secrets)
        else value
        for name, value in fields.items()
    }


def format_event(name: str, fields: Fields | None = None) -> str:
    """One line, `event=<name> key=value`. A value that is not a plain word is quoted."""
    parts = [f"event={name}"]
    for key, value in (fields or {}).items():
        text = str(value).lower() if isinstance(value, bool) else str(value)
        parts.append(f"{key}={text if _PLAIN_WORD.fullmatch(text) else json.dumps(text)}")
    return " ".join(parts)


class EventLog:
    """Used from the event loop only."""

    def __init__(
        self, *, pipeline: Pipeline, common: Fields, secrets: Sequence[str], write_line: WriteLine
    ) -> None:
        self._pipeline = pipeline
        self._logger = pipeline.provider.get_logger("core")
        self._common = dict(common)
        self._secrets = tuple(secrets)
        self._write_line = write_line
        self._dropped = 0

    def __call__(self, name: str, **fields: FieldValue) -> bool:
        """Answers False when the export queue is full: the event is then on stdout only."""
        safe = self._safe(fields)
        self._write_line(format_event(name, safe))
        accepted = self._record(name, safe)
        if not accepted:
            self._dropped += 1
        if self._dropped > 0:
            # The loss is itself an event, sent as soon as there is room for it.
            lost = self._safe({"count": self._dropped})
            if self._record("export_records_dropped", lost):
                self._write_line(format_event("export_records_dropped", lost))
                self._dropped = 0
        return accepted

    def only_stdout(self, name: str, **fields: FieldValue) -> None:
        self._write_line(format_event(name, self._safe(fields)))

    def _safe(self, fields: Fields) -> dict[str, FieldValue]:
        return redact({**self._common, **fields}, self._secrets)

    def _record(self, name: str, safe: Fields) -> bool:
        if not self._pipeline.reserve():
            return False
        self._logger.emit(
            timestamp=time.time_ns(),
            event_name=name,
            severity_number=SeverityNumber.INFO,
            severity_text="INFO",
            body=format_event(name, safe),
            attributes={"event": name, **safe},
        )
        return True


class Tally:
    """Counts identical events and reports each kind once per window, with a `count`.

    Otherwise an anonymous flood of requests would push the real events out of the export queue.
    """

    def __init__(self, log: Callable[..., object], event: str, window_s: float) -> None:
        self._log = log
        self._event = event
        self._window_s = window_s
        self._counts: Counter[tuple[tuple[str, str], ...]] = Counter()
        self._timer: asyncio.TimerHandle | None = None

    def add(self, **fields: str) -> None:
        self._counts[tuple(sorted(fields.items()))] += 1
        if self._timer is None:
            self._timer = asyncio.get_running_loop().call_later(self._window_s, self.report)

    def report(self) -> None:
        if self._timer is not None:
            self._timer.cancel()
            self._timer = None
        counts, self._counts = self._counts, Counter()
        for fields, count in counts.items():
            self._log(self._event, **dict(fields), count=count)


class LibraryLogs(logging.Handler):
    """Takes over Python logging. Libraries put exception texts and addresses in their messages, so only
    the logger's name and the level are kept."""

    def __init__(self, log: EventLog, window_s: float) -> None:
        super().__init__(logging.WARNING)
        self._loop = asyncio.get_running_loop()
        self._exported = Tally(log, "library_log", window_s)
        # Exporting what the exporter says about its own failures would feed those failures.
        self._stdout_only = Tally(log.only_stdout, "library_log", window_s)
        root = logging.getLogger()
        self._previous = (root.handlers[:], root.level)
        root.handlers[:] = [self]
        root.setLevel(logging.WARNING)

    def emit(self, record: logging.LogRecord) -> None:
        # The HTTP libraries below the exporter log under their own names, in the thread of the export.
        about_export = EXPORTING.get() or record.name.startswith("opentelemetry")
        tally = self._stdout_only if about_export else self._exported
        # Libraries log from any thread. Once the loop is closed, there is nothing left to report to.
        with contextlib.suppress(RuntimeError):
            self._loop.call_soon_threadsafe(self._add, tally, record.name, record.levelname.lower())

    @staticmethod
    def _add(tally: Tally, name: str, level: str) -> None:
        tally.add(logger=name, level=level)

    def report(self) -> None:
        self._exported.report()
        self._stdout_only.report()

    def restore(self) -> None:
        root = logging.getLogger()
        root.handlers[:], level = self._previous
        root.setLevel(level)
