import asyncio
import contextlib
import signal
import socket
import sys
import threading
import time
from collections.abc import AsyncIterator
from dataclasses import replace

import pytest

from core.observability.exporter import ExportOutcome
from core.server.start import StartupError, start_server
from core.testing.collector import (
    ACCEPTED,
    DRIPPING,
    INVALID_REPLIES,
    SILENT,
    VALID_REPLIES,
    FakeCollector,
    Reply,
)
from core.testing.connector import echo, sample
from core.testing.harness import GRACE_S, Harness, post, prepared, raw_call, started, valid_env

CALL = raw_call("sample_echo", {"text": "hello"})
# A process that serves the sample connector, whose tool takes a while.
PROCESS = """
import asyncio, sys
from dataclasses import replace
from core.server.start import run_connector
from core.testing.connector import echo, sample

async def slow(given, context):
    await asyncio.sleep(0.5)
    return await echo.run(given, context)

sys.exit(run_connector(replace(sample, tools=(replace(echo, run=slow),))))
"""


async def status(harness: Harness) -> int:
    return (await post(harness.url, json=CALL)).status_code


@pytest.mark.parametrize("name", INVALID_REPLIES)
async def test_an_invalid_reply_prevents_the_start(name: str) -> None:
    async with prepared(sample) as harness:
        harness.collector.reply = lambda received: (
            INVALID_REPLIES[name] if "server_started" in received.names else ACCEPTED
        )
        with pytest.raises(StartupError, match="observability_not_confirmed"):
            await start_server(sample, harness.options)


@pytest.mark.parametrize("name", INVALID_REPLIES)
async def test_an_invalid_reply_does_not_reopen_the_gate(name: str) -> None:
    async with started(sample) as harness:
        harness.clock.advance(GRACE_S)
        harness.collector.reply = lambda _: INVALID_REPLIES[name]
        await harness.running.heartbeat()
        assert await status(harness) == 503
        harness.collector.reply = lambda _: ACCEPTED
        await harness.running.heartbeat()
        assert await status(harness) == 200


@pytest.mark.parametrize("name", VALID_REPLIES)
async def test_a_valid_reply_starts_the_server_and_reopens_the_gate(name: str) -> None:
    async with prepared(sample) as harness:
        harness.collector.reply = lambda _: VALID_REPLIES[name]
        harness.server = await start_server(sample, harness.options)
        harness.clock.advance(GRACE_S)
        assert await status(harness) == 503
        await harness.running.heartbeat()
        assert await status(harness) == 200
        await harness.running.close()


async def test_a_heartbeat_without_an_answer_does_not_prevent_the_next_one(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("core.observability.exporter.EXPORT_TIMEOUT_S", 0.3)
    async with started(sample) as harness:
        harness.clock.advance(GRACE_S)
        harness.collector.reply = lambda _: SILENT
        await harness.running.heartbeat()
        assert await status(harness) == 503
        harness.collector.reply = lambda _: ACCEPTED
        await harness.running.heartbeat()
        assert await status(harness) == 200
        # The first export and the two heartbeats: the lost one was really sent.
        assert harness.collector.names().count("export_heartbeat") == 2


async def test_a_reply_sent_byte_by_byte_does_not_prevent_the_next_heartbeat(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("core.observability.exporter.EXPORT_TIMEOUT_S", 0.3)
    async with started(sample) as harness:
        harness.clock.advance(GRACE_S)
        harness.collector.reply = lambda _: DRIPPING
        await asyncio.wait_for(harness.running.heartbeat(), 3)
        assert await status(harness) == 503
        harness.collector.reply = lambda _: ACCEPTED
        await asyncio.wait_for(harness.running.heartbeat(), 3)
        assert await status(harness) == 200


async def test_a_heartbeat_whose_outcome_never_comes_is_given_up(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("core.server.start.HEARTBEAT_WAIT_S", 0.1)
    async with started(sample) as harness:
        harness.clock.advance(GRACE_S)
        with monkeypatch.context() as lost:
            lost.setattr(harness.running, "_settle", lambda _: None)
            await asyncio.wait_for(harness.running.heartbeat(), 2)
        assert await status(harness) == 503
        await harness.running.heartbeat()
        assert await status(harness) == 200


async def test_sends_heartbeats_on_its_own(monkeypatch: pytest.MonkeyPatch) -> None:
    async with prepared(sample) as harness:
        sleep = asyncio.sleep
        waits: list[float] = []

        async def fast(seconds: float) -> None:
            waits.append(seconds)
            await sleep(0.01 if seconds == GRACE_S / 3 else seconds)

        monkeypatch.setattr("core.server.start.asyncio.sleep", fast)
        harness.server = await start_server(sample, harness.options)
        async with asyncio.timeout(5):
            while harness.collector.names().count("export_heartbeat") < 2:
                await sleep(0.01)
        await harness.running.close()
        assert GRACE_S / 3 in waits


async def test_announces_what_it_runs() -> None:
    async with started(sample) as harness:
        [line] = harness.events("server_started")
        build = harness.options.env["BUILD_SHA"]
        fields = "version=1.2.3 auth_mode=token upstream_access=none"
        assert line == f"event=server_started build_sha={build} {fields}"
    assert harness.collector.names()[-1] == "server_stopped"


async def test_stops_within_a_time_limit_when_the_last_export_hangs(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("core.server.start.LAST_EXPORT_WAIT_S", 0.2)
    async with prepared(sample) as harness:
        harness.server = await start_server(sample, harness.options)
        harness.collector.reply = lambda _: SILENT
        begin = time.monotonic()
        await harness.running.close()
        assert time.monotonic() - begin < 2


async def test_refuses_an_invalid_connector_before_anything_else() -> None:
    async with prepared(sample) as harness:
        with pytest.raises(StartupError, match="invalid_connector:tool_not_read_only"):
            await start_server(replace(sample, tools=(replace(echo, read_only=False),)), harness.options)
        assert harness.lines == []


async def test_refuses_a_port_already_in_use() -> None:
    before = threading.enumerate()
    with socket.create_server(("127.0.0.1", 0)) as taken:
        async with prepared(sample) as harness:
            options = replace(harness.options, port=taken.getsockname()[1])
            with pytest.raises(StartupError, match="port_unavailable"):
                await start_server(sample, options)
            assert harness.collector.received == []
            assert [t.name for t in threading.enumerate() if t not in before] == []


async def test_an_outcome_that_comes_after_the_loop_is_ignored() -> None:
    async with started(sample) as harness:
        server = harness.running
    loop = asyncio.new_event_loop()
    loop.close()
    server._loop = loop
    server._from_export_thread(ExportOutcome(True, frozenset(), 0.0))


async def test_leaves_the_signals_to_the_process() -> None:
    before = [signal.getsignal(number) for number in (signal.SIGTERM, signal.SIGINT)]
    async with started(sample):
        assert [signal.getsignal(number) for number in (signal.SIGTERM, signal.SIGINT)] == before


@contextlib.asynccontextmanager
async def process(
    collector: FakeCollector, port: int, **env: str
) -> AsyncIterator[asyncio.subprocess.Process]:
    variables = {**valid_env(sample, collector.url), "PORT": str(port), **env}
    child = await asyncio.create_subprocess_exec(
        sys.executable,
        "-c",
        PROCESS,
        env=variables,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    try:
        yield child
    finally:
        if child.returncode is None:
            child.kill()
            await child.wait()


def free_port() -> int:
    with socket.create_server(("127.0.0.1", 0)) as listener:
        port: int = listener.getsockname()[1]
        return port


async def exported(collector: FakeCollector, name: str) -> None:
    async with asyncio.timeout(15):
        while name not in collector.names():  # noqa: ASYNC110
            await asyncio.sleep(0.02)


async def ended(child: asyncio.subprocess.Process) -> tuple[int | None, str]:
    out, err = await asyncio.wait_for(child.communicate(), 15)
    assert err == b""
    return child.returncode, out.decode()


@pytest.mark.parametrize("number", [signal.SIGTERM, signal.SIGINT])
async def test_a_signal_at_rest_stops_it_cleanly(number: signal.Signals) -> None:
    async with FakeCollector() as collector, process(collector, free_port()) as child:
        await exported(collector, "server_started")
        await asyncio.sleep(0.2)
        child.send_signal(number)
        code, out = await ended(child)
        assert (code, collector.names()[-1]) == (0, "server_stopped")
        assert "event=server_stopped" in out


async def test_a_signal_lets_the_running_call_finish() -> None:
    port = free_port()
    async with FakeCollector() as collector, process(collector, port) as child:
        await exported(collector, "server_started")
        await asyncio.sleep(0.2)
        call = asyncio.create_task(post(f"http://127.0.0.1:{port}/mcp", json=CALL))
        assert child.stdout is not None
        async with asyncio.timeout(5):
            while b"event=tool_called" not in (line := await child.stdout.readline()):
                assert line, "the process ended before the call"
        child.send_signal(signal.SIGTERM)
        assert "hello" in (await call).text
        assert (await ended(child))[0] == 0
        assert collector.names()[-2:] == ["tool_completed", "server_stopped"]


async def test_a_signal_during_the_start_stops_it() -> None:
    async with FakeCollector(reply=lambda _: SILENT) as collector:
        async with process(collector, free_port(), OBS_STARTUP_TIMEOUT_S="60") as child:
            await exported(collector, "server_started")
            child.send_signal(signal.SIGTERM)
            assert (await ended(child))[0] == 0


async def test_the_process_says_why_it_cannot_start() -> None:
    async with FakeCollector(reply=lambda _: Reply(status=401)) as collector:
        async with process(collector, free_port()) as child:
            code, out = await ended(child)
            assert (code, out.splitlines()[-1]) == (
                1,
                "event=server_start_refused reason=observability_not_confirmed",
            )
        async with process(collector, free_port(), AUTH_TOKEN="short", BUILD_SHA="") as child:  # noqa: S106
            assert await ended(child) == (
                1,
                "event=config_invalid variable=AUTH_TOKEN reason=shorter_than_32_characters\n"
                "event=config_invalid variable=BUILD_SHA reason=missing\n"
                "event=server_start_refused reason=invalid_configuration\n",
            )
