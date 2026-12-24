"""Start-up, heartbeat and shutdown of one connector."""

import asyncio
import contextlib
import os
import signal
import socket
import sys
import threading
import time
from collections.abc import Callable, Iterator, Mapping
from dataclasses import dataclass

import uvicorn

from core.config.load import LOOPBACK, ConfigError, CoreConfig, load_config
from core.observability.events import EventLog, LibraryLogs, WriteLine, format_event
from core.observability.exporter import Clock, ExportOutcome, Pipeline
from core.observability.gate import STARTUP_EVENT, Gate
from core.server.http import Application
from core.server.manifest import Connector, connector_problems
from core.server.tools import ToolRuntime, create_mcp_server

HEARTBEAT_EVENT = "export_heartbeat"
# Longer than an export may take, and no longer than the shortest interval between two heartbeats.
HEARTBEAT_WAIT_S = 10.0
RUNNING_CALLS_WAIT_S = 10
LAST_EXPORT_WAIT_S = 10.0
LIBRARY_LOG_WINDOW_S = 10.0


class StartupError(Exception):
    """A reason to stop before serving. It carries identifiers only, never a value."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


@dataclass(frozen=True, slots=True, kw_only=True)
class StartOptions:
    env: Mapping[str, str]
    write_line: WriteLine
    now: Clock = time.monotonic
    # Overrides PORT; tests pass 0 to get a free one.
    port: int | None = None
    # Called once the port is open, while the gate is still closed.
    on_listening: Callable[[int], None] = lambda _: None


class _HttpServer(uvicorn.Server):
    @contextlib.contextmanager
    def capture_signals(self) -> Iterator[None]:
        """uvicorn would replace the handlers of `run_connector`, and raise each signal again once stopped:
        without a handler, that kills the process before the last events are exported."""
        yield


class _Outcomes:
    """Tells the outcome of the next export that contains a given event."""

    def __init__(self) -> None:
        self._waiting: dict[str, asyncio.Future[bool]] = {}

    def next(self, event_name: str) -> asyncio.Future[bool]:
        future = asyncio.get_running_loop().create_future()
        self._waiting[event_name] = future
        return future

    def settle(self, outcome: ExportOutcome) -> None:
        for name in outcome.event_names & self._waiting.keys():
            future = self._waiting.pop(name)
            if not future.done():
                future.set_result(outcome.confirmed)


async def _in_time(confirmation: asyncio.Future[bool], limit_s: float) -> bool:
    try:
        return await asyncio.wait_for(confirmation, limit_s)
    except TimeoutError:
        return False


def _in_background(work: Callable[[], object]) -> asyncio.Event:
    """Runs blocking work in a thread that cannot keep the process alive; the event is set at its end."""
    loop, done = asyncio.get_running_loop(), asyncio.Event()

    def run() -> None:
        try:
            work()
        finally:
            with contextlib.suppress(RuntimeError):  # the loop may be closed by then
                loop.call_soon_threadsafe(done.set)

    threading.Thread(target=run, daemon=True).start()
    return done


def _bind(config: CoreConfig, port: int) -> socket.socket:
    local = config.public_base_url.hostname in LOOPBACK
    listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        # All interfaces only when deployed: in the cluster, the NetworkPolicy decides who connects.
        listener.bind(("127.0.0.1" if local else "0.0.0.0", port))  # noqa: S104
    except OSError:
        listener.close()
        raise StartupError("port_unavailable") from None
    return listener


class RunningServer:
    """A started connector. Everything here runs on the event loop, except the exports themselves."""

    def __init__(self, connector: Connector, config: CoreConfig, options: StartOptions) -> None:
        # First, because it is the step that may fail: nothing else has been started yet.
        self._listener = _bind(config, config.port if options.port is None else options.port)
        self.port: int = self._listener.getsockname()[1]
        self._connector = connector
        self._config = config
        self._loop = asyncio.get_running_loop()
        self._gate = Gate(config.fail_closed_after_s, options.now)
        self._outcomes = _Outcomes()
        self._degraded = False
        self._heartbeat_lock = asyncio.Lock()
        self._heartbeats: asyncio.Task[None] | None = None
        self._pipeline = Pipeline(
            url=config.otlp_logs_url,
            headers=config.otlp_headers,
            service_name=f"mcp-{connector.name}",
            on_outcome=self._from_export_thread,
            now=options.now,
        )
        self._log = EventLog(
            pipeline=self._pipeline,
            common={"build_sha": config.build_sha},
            secrets=config.secrets,
            write_line=options.write_line,
        )
        runtime = ToolRuntime(connector, config.connector, self._gate, self._log, options.now)
        self._application = Application(
            mcp=create_mcp_server(runtime),
            public=config.public_base_url,
            token=config.auth_token,
            gate=self._gate,
            log=self._log,
        )
        self._library_logs = LibraryLogs(self._log, LIBRARY_LOG_WINDOW_S)
        self._http = _HttpServer(
            uvicorn.Config(
                self._application,
                log_config=None,
                access_log=False,
                server_header=False,
                ws="none",
                lifespan="on",
                timeout_graceful_shutdown=RUNNING_CALLS_WAIT_S,
            )
        )
        # Ends only when the server stops, on request or not.
        self.serving = asyncio.create_task(self._http.serve(sockets=[self._listener]))

    async def start(self, on_listening: Callable[[int], None]) -> None:
        while not self._http.started:
            if self.serving.done():
                raise StartupError("http_server_failed")
            await asyncio.sleep(0.01)
        confirmation = self._outcomes.next(STARTUP_EVENT)
        self._log(
            STARTUP_EVENT,
            version=self._connector.version,
            auth_mode=self._config.auth_mode,
            upstream_access=self._connector.upstream_access,
        )
        self._flush()
        on_listening(self.port)
        if not await _in_time(confirmation, self._config.startup_timeout_s):
            raise StartupError("observability_not_confirmed")
        self._heartbeats = asyncio.create_task(self._beat())

    async def _beat(self) -> None:
        while True:
            await asyncio.sleep(self._config.fail_closed_after_s / 3)
            await self.heartbeat()

    async def heartbeat(self) -> None:
        """Sends a heartbeat and waits, for a bounded time, until its export succeeded or failed."""
        self._watch()
        # One at a time: a second one would take the outcome of the first for its own.
        async with self._heartbeat_lock:
            confirmation = self._outcomes.next(HEARTBEAT_EVENT)
            # A record refused by a full queue will never be exported: there is nothing to wait for.
            if self._log(HEARTBEAT_EVENT):
                self._flush()
                await _in_time(confirmation, HEARTBEAT_WAIT_S)

    async def close(self) -> None:
        """Stops accepting, finishes the running calls, then exports the last events."""
        await self._stop_serving()
        self._application.report_refusals()
        self._library_logs.report()
        self._log("server_stopped")
        done = _in_background(self._pipeline.provider.shutdown)
        with contextlib.suppress(TimeoutError):
            await asyncio.wait_for(done.wait(), LAST_EXPORT_WAIT_S)
        self._library_logs.restore()

    async def abandon(self) -> None:
        """Stops without waiting for the export, which is not working."""
        await self._stop_serving()
        self._library_logs.report()
        _in_background(self._pipeline.provider.shutdown)
        self._library_logs.restore()

    async def _stop_serving(self) -> None:
        if self._heartbeats is not None:
            self._heartbeats.cancel()
        self._http.should_exit = True
        await asyncio.wait({self.serving})
        self._listener.close()

    def _flush(self) -> None:
        _in_background(self._pipeline.provider.force_flush)

    def _from_export_thread(self, outcome: ExportOutcome) -> None:
        with contextlib.suppress(RuntimeError):  # the loop may be closed by then
            self._loop.call_soon_threadsafe(self._settle, outcome)

    def _settle(self, outcome: ExportOutcome) -> None:
        self._gate.record(outcome)
        self._outcomes.settle(outcome)
        self._watch()

    def _watch(self) -> None:
        """Says once when the gate closes, and once when it reopens."""
        if not self._gate.startup_confirmed or self._gate.is_open() != self._degraded:
            return
        self._degraded = not self._degraded
        if self._degraded:
            self._log("export_degraded", since_s=round(self._gate.silent_for_s()))
        else:
            self._log("export_recovered")


async def start_server(connector: Connector, options: StartOptions) -> RunningServer:
    """Starts one connector, or raises ConfigError or StartupError."""
    problems = connector_problems(connector)
    if problems:
        raise StartupError(f"invalid_connector:{','.join(problems)}")
    config = load_config(options.env, connector.name, connector.config)
    server = RunningServer(connector, config, options)
    try:
        await server.start(options.on_listening)
    except BaseException:
        await server.abandon()
        raise
    return server


def write_stdout(line: str) -> None:
    sys.stdout.write(f"{line}\n")
    sys.stdout.flush()


def refuse_start(reason: str) -> int:
    """Says why on stdout, and returns the exit code."""
    write_stdout(format_event("server_start_refused", {"reason": reason}))
    return 1


async def _run_until_signal(connector: Connector) -> int:
    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    # Installed first: as process 1 of a container, an unhandled signal would be ignored.
    for number in (signal.SIGTERM, signal.SIGINT):
        loop.add_signal_handler(number, stop.set)
    stopping = asyncio.create_task(stop.wait())
    starting = asyncio.create_task(
        start_server(connector, StartOptions(env=os.environ, write_line=write_stdout))
    )
    await asyncio.wait({starting, stopping}, return_when=asyncio.FIRST_COMPLETED)
    if not starting.done():
        starting.cancel()
        await asyncio.wait({starting})
        return 0
    server = await starting
    await asyncio.wait({server.serving, stopping}, return_when=asyncio.FIRST_COMPLETED)
    crashed = not stop.is_set()
    await server.close()
    return 1 if crashed else 0


def run_connector(connector: Connector) -> int:
    """Runs until SIGTERM or SIGINT. Returns the exit code of the process: 1 when it cannot start."""
    try:
        return asyncio.run(_run_until_signal(connector))
    except ConfigError as error:
        for problem in error.problems:
            fields = {"variable": problem.variable, "reason": problem.reason}
            write_stdout(format_event("config_invalid", fields))
        return refuse_start("invalid_configuration")
    except StartupError as error:
        return refuse_start(error.reason)
    except Exception:  # noqa: BLE001 - its text may quote a value
        return refuse_start("internal")
