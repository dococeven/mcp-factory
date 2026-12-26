import asyncio
import logging
import threading
import warnings

import pytest
import requests
from opentelemetry.proto.collector.logs.v1.logs_service_pb2 import ExportLogsServiceRequest

from core.observability.events import EventLog, LibraryLogs, Tally, format_event, redact
from core.observability.exporter import MAX_QUEUE_SIZE, Pipeline
from core.testing.collector import FakeCollector

SECRET = "a-secret-value"  # noqa: S105  # pragma: allowlist secret


def event_log(url: str, lines: list[str]) -> tuple[EventLog, Pipeline]:
    pipeline = Pipeline(url=f"{url}/v1/logs", headers={}, service_name="mcp-test", on_outcome=lambda _: None)
    log = EventLog(pipeline=pipeline, common={"build": "abc"}, secrets=[SECRET], write_line=lines.append)
    return log, pipeline


@pytest.mark.parametrize("name", ["password", "client_secret", "Token", "api_key", "credentials"])
def test_redacts_by_name(name: str) -> None:
    assert redact({name: "x", "other": "x"}, []) == {name: "[redacted]", "other": "x"}


def test_redacts_a_value_that_contains_a_secret() -> None:
    assert redact({"a": f"x{SECRET}x", "b": 3}, [SECRET]) == {"a": "[redacted]", "b": 3}


def test_formats_one_line_and_quotes_what_is_not_a_plain_word() -> None:
    line = format_event(
        "x", {"a": "plain-1.2", "b": "two words", "c": "line\nevent=fake", "d": True, "e": ""}
    )
    assert line == r'event=x a=plain-1.2 b="two words" c="line\nevent=fake" d=true e=""'


async def test_exports_the_same_fields_as_the_line() -> None:
    lines: list[str] = []
    async with FakeCollector() as collector:
        log, pipeline = event_log(collector.url, lines)
        assert log("something", count=2, note=SECRET)
        await asyncio.to_thread(pipeline.provider.shutdown)
    assert lines == ["event=something build=abc count=2 note=[redacted]"]
    request = ExportLogsServiceRequest.FromString(collector.received[0].raw)
    [resource] = request.resource_logs
    assert {a.key: a.value.string_value for a in resource.resource.attributes} == {"service.name": "mcp-test"}
    [record] = resource.scope_logs[0].log_records
    assert (record.event_name, record.body.string_value) == ("something", lines[0])
    assert {attribute.key for attribute in record.attributes} == {"event", "build", "count", "note"}
    assert record.time_unix_nano > 0
    assert SECRET.encode() not in collector.received[0].raw


async def test_reports_the_records_it_could_not_queue() -> None:
    lines: list[str] = []
    async with FakeCollector() as collector:
        log, pipeline = event_log(collector.url, lines)
        while pipeline.reserve():
            pass
        assert [log("lost"), log("lost")] == [False, False]
        assert lines == ["event=lost build=abc"] * 2
        pipeline._release(MAX_QUEUE_SIZE)
        assert log("kept")
        assert lines[2:] == ["event=kept build=abc", "event=export_records_dropped build=abc count=2"]
        assert log("kept")
        assert lines[4:] == ["event=kept build=abc"]
        await asyncio.to_thread(pipeline.provider.shutdown)


async def test_a_tally_reports_each_kind_once_per_window() -> None:
    seen: list[tuple[str, dict[str, object]]] = []
    tally = Tally(lambda name, **fields: seen.append((name, fields)), "refused", 0.02)
    for code in ("a", "b", "a"):
        tally.add(code=code)
    assert seen == []
    await asyncio.sleep(0.06)
    assert seen == [("refused", {"code": "a", "count": 2}), ("refused", {"code": "b", "count": 1})]
    tally.add(code="a")
    tally.report()
    assert seen[2:] == [("refused", {"code": "a", "count": 1})]


async def test_library_logs_keep_the_name_and_the_level_only() -> None:
    lines: list[str] = []
    before = logging.getLogger().handlers[:]
    async with FakeCollector() as collector:
        log, pipeline = event_log(collector.url, lines)
        library_logs = LibraryLogs(log, 60)
        try:
            logging.getLogger("some.library").error("text with %s", SECRET)
            logging.getLogger("some.library").info("ignored")
            thread = threading.Thread(target=logging.getLogger("opentelemetry.x").warning, args=("failed",))
            thread.start()
            thread.join()
            await asyncio.sleep(0)
            library_logs.report()
        finally:
            library_logs.restore()
        await asyncio.to_thread(pipeline.provider.shutdown)
    assert sorted(lines) == [
        "event=library_log build=abc level=error logger=some.library count=1",
        "event=library_log build=abc level=warning logger=opentelemetry.x count=1",
    ]
    # What the exporter says about itself is not exported.
    assert collector.names() == ["library_log"]
    assert b"opentelemetry.x" not in collector.received[0].raw
    assert logging.getLogger().handlers == before


async def test_what_any_library_logs_during_an_export_is_not_exported(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def warn(_response: requests.Response, _body: bytes) -> bool:
        logging.getLogger("urllib3.connectionpool").warning("retrying")
        return True

    monkeypatch.setattr("core.observability.exporter.is_full_acceptance", warn)
    lines: list[str] = []
    async with FakeCollector() as collector:
        log, pipeline = event_log(collector.url, lines)
        library_logs = LibraryLogs(log, 60)
        try:
            log("first")
            await asyncio.to_thread(pipeline.provider.force_flush)
            # The same library, outside an export: exported as usual.
            logging.getLogger("urllib3.connectionpool").error("elsewhere")
            await asyncio.sleep(0)
            library_logs.report()
        finally:
            library_logs.restore()
        await asyncio.to_thread(pipeline.provider.shutdown)
    assert "event=library_log build=abc level=warning logger=urllib3.connectionpool count=1" in lines
    assert collector.names() == ["first", "library_log"]
    assert b"warning" not in collector.received[1].raw


def test_a_library_may_log_after_the_loop_is_closed() -> None:
    async def install() -> LibraryLogs:
        log, pipeline = event_log("http://127.0.0.1:1", [])
        pipeline.provider.shutdown()
        return LibraryLogs(log, 60)

    library_logs = asyncio.run(install())
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            logging.getLogger("late").error("nobody listens")
    finally:
        library_logs.restore()
