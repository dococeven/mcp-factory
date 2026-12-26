"""The official OTLP exporter, and the proof that the collector accepted what it sent.

The exporter reports a success for every status from 200 to 399, whatever the reply says. Its result is
therefore necessary, never sufficient: the reply itself is read, through the `session` option.
"""

import threading
import time
from collections.abc import Callable, Mapping, Sequence
from contextvars import ContextVar
from dataclasses import dataclass
from typing import Never

import requests
import urllib3
from google.protobuf.message import DecodeError
from google.protobuf.unknown_fields import UnknownFieldSet
from opentelemetry.exporter.otlp.proto.http import Compression
from opentelemetry.exporter.otlp.proto.http.log_exporter import OTLPLogExporter
from opentelemetry.proto.collector.logs.v1.logs_service_pb2 import ExportLogsServiceResponse
from opentelemetry.sdk.logs import LoggerProvider, ReadableLogRecord
from opentelemetry.sdk.logs.export import BatchLogRecordProcessor, LogRecordExporter, LogRecordExportResult
from opentelemetry.sdk.resources import Resource

EXPORT_TIMEOUT_S = 5.0
MAX_QUEUE_SIZE = 2048
MAX_REPLY_BYTES = 64 * 1024
PROTOBUF = "application/x-protobuf"
# True in the thread that runs an export, for as long as it lasts.
EXPORTING: ContextVar[bool] = ContextVar("exporting", default=False)


# Monotonic, in seconds: a change of the system time must not move the gate.
type Clock = Callable[[], float]


@dataclass(frozen=True, slots=True)
class ExportOutcome:
    # True only when a valid reply proves that every record of the batch was accepted.
    confirmed: bool
    event_names: frozenset[str]
    # When the export ended, not when its outcome is handled.
    ended_at: float


def _read_body(response: requests.Response, deadline: float) -> bytes:
    """The timeout of `requests` only limits the silence between two reads: a reply sent byte by byte would
    hold the only export thread for as long as it lasts."""
    body = b""
    try:
        while chunk := response.raw.read1(4096, decode_content=True):
            body += chunk
            if time.monotonic() > deadline or len(body) > MAX_REPLY_BYTES:
                response.close()
                raise requests.ReadTimeout("collector reply too slow or too long")
    except urllib3.exceptions.HTTPError as error:
        # The exporter handles the exceptions of `requests` only.
        raise requests.ConnectionError("collector reply interrupted") from error
    return body


def is_full_acceptance(response: requests.Response, body: bytes) -> bool:
    """Whether this reply proves that every record was accepted. Anything unexpected is a no."""
    content_type = response.headers.get("content-type", "").partition(";")[0].strip().lower()
    if response.status_code != 200 or content_type != PROTOBUF:
        return False
    reply = ExportLogsServiceResponse()
    try:
        reply.ParseFromString(body)
    except DecodeError:
        return False
    # The parser keeps what it does not know instead of refusing it.
    if len(UnknownFieldSet(reply)) > 0 or len(UnknownFieldSet(reply.partial_success)) > 0:
        return False
    return reply.partial_success.rejected_log_records == 0


class ConfirmingExporter(LogRecordExporter):
    """Passes everything to the official exporter and reports what became of each batch.

    The batch processor runs one export at a time, under its own lock, so the last reply seen belongs to
    the export in progress.
    """

    def __init__(
        self,
        inner: LogRecordExporter,
        session: requests.Session,
        on_start: Callable[[int], None],
        on_outcome: Callable[[ExportOutcome], None],
        now: Clock,
    ) -> None:
        self._now = now
        self._deadline = 0.0
        self._inner = inner
        self._on_start = on_start
        self._on_outcome = on_outcome
        self._accepted = False
        session.hooks["response"].append(self._read_reply)

    def _read_reply(self, response: requests.Response, *_: object, **__: object) -> None:
        self._accepted = False
        self._accepted = is_full_acceptance(response, _read_body(response, self._deadline))

    def export(self, batch: Sequence[ReadableLogRecord]) -> LogRecordExportResult:
        self._accepted = False
        self._deadline = time.monotonic() + EXPORT_TIMEOUT_S
        self._on_start(len(batch))
        result = LogRecordExportResult.FAILURE
        exporting = EXPORTING.set(True)
        try:
            result = self._inner.export(batch)
        finally:
            EXPORTING.reset(exporting)
            names = frozenset(record.log_record.event_name or "" for record in batch)
            confirmed = result is LogRecordExportResult.SUCCESS and self._accepted
            self._on_outcome(ExportOutcome(confirmed, names, self._now()))
        return result

    def force_flush(self, timeout_millis: int = 10_000) -> bool:
        return self._inner.force_flush(timeout_millis)

    def shutdown(self, timeout_millis: float = 30_000, **_: Never) -> None:
        self._inner.shutdown(timeout_millis)


class Pipeline:
    """The export chain. The processor drops records silently when its queue is full, so the queue is
    counted here and a full one is refused before it is reached."""

    def __init__(
        self,
        *,
        url: str,
        headers: Mapping[str, str],
        service_name: str,
        on_outcome: Callable[[ExportOutcome], None],
        now: Clock = time.monotonic,
    ) -> None:
        self._lock = threading.Lock()
        self._queued = 0
        session = requests.Session()
        # Otherwise proxy variables and .netrc could redirect the export or replace its credential.
        session.trust_env = False
        official = OTLPLogExporter(
            endpoint=url,
            headers=dict(headers),
            timeout=EXPORT_TIMEOUT_S,
            compression=Compression.NoCompression,
            session=session,
        )
        self.provider = LoggerProvider(
            resource=Resource({"service.name": service_name}), shutdown_on_exit=False
        )
        self.provider.add_log_record_processor(
            BatchLogRecordProcessor(
                ConfirmingExporter(official, session, self._release, on_outcome, now),
                max_queue_size=MAX_QUEUE_SIZE,
                max_export_batch_size=512,
                schedule_delay_millis=1000,
            )
        )

    def reserve(self) -> bool:
        """Asks for room for one record; False means that the record would be lost."""
        with self._lock:
            if self._queued >= MAX_QUEUE_SIZE:
                return False
            self._queued += 1
            return True

    def _release(self, records: int) -> None:
        with self._lock:
            self._queued -= records
