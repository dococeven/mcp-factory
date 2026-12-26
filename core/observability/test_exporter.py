import asyncio
import io
from collections.abc import Callable

import pytest
import requests
import urllib3
from opentelemetry.sdk.logs import LoggerProvider
from opentelemetry.sdk.logs.export import LogRecordExporter, LogRecordExportResult, SimpleLogRecordProcessor

from core.observability.exporter import (
    MAX_QUEUE_SIZE,
    MAX_REPLY_BYTES,
    ConfirmingExporter,
    ExportOutcome,
    Pipeline,
)
from core.observability.gate import STARTUP_EVENT, Gate
from core.testing.collector import (
    ACCEPTED,
    INVALID_REPLIES,
    SILENT,
    VALID_REPLIES,
    FakeCollector,
    Reply,
    partial,
)
from core.testing.harness import ManualClock


def pipeline_to(url: str, outcomes: list[ExportOutcome]) -> Pipeline:
    return Pipeline(url=f"{url}/v1/logs", headers={}, service_name="mcp-test", on_outcome=outcomes.append)


async def send(pipeline: Pipeline, name: str) -> None:
    pipeline.provider.get_logger("test").emit(event_name=name, body=name)
    await asyncio.to_thread(pipeline.provider.force_flush)


async def outcome_of(answer: Callable[[int], Reply]) -> tuple[ExportOutcome, int]:
    """Exports one event to a collector that answers the nth request with `answer(n)`."""
    outcomes: list[ExportOutcome] = []
    async with FakeCollector() as collector:
        collector.reply = lambda _: answer(len(collector.received))
        pipeline = pipeline_to(collector.url, outcomes)
        await send(pipeline, "one")
        await asyncio.to_thread(pipeline.provider.shutdown)
    [outcome] = outcomes
    assert outcome.event_names == {"one"}
    return outcome, len(collector.received)


@pytest.mark.parametrize("name", VALID_REPLIES)
async def test_confirms_a_valid_reply(name: str) -> None:
    outcome, _ = await outcome_of(lambda _: VALID_REPLIES[name])
    assert outcome.confirmed


@pytest.mark.parametrize("name", INVALID_REPLIES)
async def test_does_not_confirm_an_invalid_reply(name: str) -> None:
    outcome, _ = await outcome_of(lambda _: INVALID_REPLIES[name])
    assert not outcome.confirmed


async def test_confirms_a_valid_reply_to_a_retry() -> None:
    outcome, requests_seen = await outcome_of(lambda n: Reply(status=503) if n == 1 else ACCEPTED)
    assert (outcome.confirmed, requests_seen) == (True, 2)


async def test_does_not_confirm_an_invalid_reply_to_a_retry() -> None:
    outcome, requests_seen = await outcome_of(lambda n: Reply(status=503) if n == 1 else Reply(status=202))
    assert (outcome.confirmed, requests_seen) == (False, 2)


async def test_does_not_confirm_without_an_answer(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("core.observability.exporter.EXPORT_TIMEOUT_S", 0.2)
    outcome, _ = await outcome_of(lambda _: SILENT)
    assert not outcome.confirmed


async def test_does_not_confirm_a_reply_that_is_too_long() -> None:
    outcome, _ = await outcome_of(lambda _: partial(0, "x" * MAX_REPLY_BYTES))
    assert not outcome.confirmed


async def test_does_not_confirm_when_nothing_listens(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("core.observability.exporter.EXPORT_TIMEOUT_S", 0.2)
    outcomes: list[ExportOutcome] = []
    pipeline = pipeline_to("http://127.0.0.1:1", outcomes)
    await send(pipeline, "one")
    pipeline.provider.shutdown()
    assert [outcome.confirmed for outcome in outcomes] == [False]


async def test_a_confirmed_export_does_not_confirm_another_one() -> None:
    """server_started is refused between two accepted exports: the gate must stay closed."""
    outcomes: list[ExportOutcome] = []
    async with FakeCollector() as collector:
        collector.reply = lambda received: (
            INVALID_REPLIES["one_rejected"] if STARTUP_EVENT in received.names else ACCEPTED
        )
        pipeline = pipeline_to(collector.url, outcomes)
        for name in ("before", STARTUP_EVENT, "after"):
            await send(pipeline, name)
        await asyncio.to_thread(pipeline.provider.shutdown)
    assert [outcome.confirmed for outcome in outcomes] == [True, False, True]
    gate = Gate(30, ManualClock())
    for outcome in outcomes:
        gate.record(outcome)
    assert not gate.is_open()


SUCCESS, FAILURE = LogRecordExportResult.SUCCESS, LogRecordExportResult.FAILURE


@pytest.mark.parametrize(
    ("result", "reply_seen", "confirmed"),
    [
        (SUCCESS, True, True),
        (SUCCESS, False, False),
        (FAILURE, True, False),
        (FAILURE, False, False),
        (None, True, False),
    ],
)
def test_needs_a_success_and_a_valid_reply_to_this_export(
    result: LogRecordExportResult | None, reply_seen: bool, confirmed: bool
) -> None:
    """`None` is an official exporter that raises."""
    session = requests.Session()

    def receive_valid_reply() -> None:
        valid = requests.Response()
        valid.status_code = 200
        valid.raw = urllib3.HTTPResponse(io.BytesIO(b""), preload_content=False)
        valid.headers["content-type"] = "application/x-protobuf"
        for hook in session.hooks["response"]:
            hook(valid)

    class Official(LogRecordExporter):
        def export(self, batch: object) -> LogRecordExportResult:
            if reply_seen:
                receive_valid_reply()
            if result is None:
                raise OSError
            return result

        def shutdown(self, timeout_millis: float = 0, **_: object) -> None:
            pass

        def force_flush(self, timeout_millis: int = 0) -> bool:
            return True

    outcomes: list[ExportOutcome] = []
    exporter = ConfirmingExporter(Official(), session, lambda _: None, outcomes.append, lambda: 0.0)
    receive_valid_reply()  # to an earlier export: it proves nothing about this one
    provider = LoggerProvider(shutdown_on_exit=False)
    provider.add_log_record_processor(SimpleLogRecordProcessor(exporter))
    provider.get_logger("test").emit(event_name="one")
    assert [outcome.confirmed for outcome in outcomes] == [confirmed]


async def test_refuses_records_when_the_queue_is_full_then_makes_room() -> None:
    async with FakeCollector() as collector:
        pipeline = pipeline_to(collector.url, [])
        assert [pipeline.reserve() for _ in range(MAX_QUEUE_SIZE + 1)] == [True] * MAX_QUEUE_SIZE + [False]
        await send(pipeline, "one")
        assert [pipeline.reserve(), pipeline.reserve()] == [True, False]
        await asyncio.to_thread(pipeline.provider.shutdown)


async def test_ignores_the_proxy_and_netrc_of_the_machine(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("HTTP_PROXY", "http://127.0.0.1:1")
    monkeypatch.setenv("http_proxy", "http://127.0.0.1:1")
    monkeypatch.setenv("no_proxy", "")
    outcome, _ = await outcome_of(lambda _: ACCEPTED)
    assert outcome.confirmed
