"""Starts a connector against a fake collector, with a clock that the test moves."""

import contextlib
from collections.abc import AsyncIterator, Callable, Mapping
from dataclasses import dataclass, field, replace
from typing import Any

import httpx2
from mcp.client.client import Client
from mcp.client.streamable_http import streamable_http_client

from core.server.manifest import Connector, Json, Tool, ToolContext
from core.server.start import RunningServer, StartOptions, start_server
from core.testing.collector import FakeCollector

TOKEN = "test-token-0123456789-0123456789-abcdef"  # noqa: S105  # pragma: allowlist secret
HEADER_SECRET = "test-collector-credential"  # noqa: S105  # pragma: allowlist secret
GRACE_S = 30
MODES = ("legacy", "2026-07-28")


class ManualClock:
    def __init__(self) -> None:
        self.time = 1000.0
        self.reads = 0

    def __call__(self) -> float:
        self.reads += 1
        return self.time

    def advance(self, seconds: float) -> None:
        self.time += seconds


def connector_values(connector: Connector) -> dict[str, str]:
    return {key.name: f"test-value-of-{key.name.lower()}" for key in connector.config}


def valid_env(connector: Connector, collector_url: str) -> dict[str, str]:
    return {
        "AUTH_MODE": "token",
        "AUTH_TOKEN": TOKEN,
        "PUBLIC_BASE_URL": "http://127.0.0.1:8080",
        "OTEL_EXPORTER_OTLP_ENDPOINT": collector_url,
        "OTEL_EXPORTER_OTLP_HEADERS": f"authorization=Bearer%20{HEADER_SECRET}",
        "OBS_STARTUP_TIMEOUT_S": "5",
        "OBS_FAIL_CLOSED_AFTER_S": str(GRACE_S),
        "BUILD_SHA": "0123456789abcdef0123456789abcdef01234567",  # pragma: allowlist secret
        **connector_values(connector),
    }


@dataclass(slots=True)
class Spy:
    """The same connector, whose tools say when their code runs."""

    connector: Connector
    calls: list[str] = field(default_factory=list)


def spy_on(connector: Connector, instead: Callable[[], Json] | None = None) -> Spy:
    calls: list[str] = []

    def spied(tool: Tool[Any]) -> Tool[Any]:
        async def run(given: Any, context: ToolContext) -> Json:  # noqa: ANN401
            calls.append(tool.name)
            return await tool.run(given, context) if instead is None else instead()

        return replace(tool, run=run)

    return Spy(replace(connector, tools=tuple(spied(tool) for tool in connector.tools)), calls)


@dataclass(slots=True)
class Harness:
    collector: FakeCollector
    clock: ManualClock
    lines: list[str]
    options: StartOptions
    server: RunningServer | None = None

    @property
    def running(self) -> RunningServer:
        assert self.server is not None
        return self.server

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.running.port}/mcp"

    def events(self, name: str) -> list[str]:
        return [line for line in self.lines if line.split(" ", 1)[0] == f"event={name}"]


@contextlib.asynccontextmanager
async def prepared(connector: Connector, **env: str | None) -> AsyncIterator[Harness]:
    """Everything but the start."""
    async with FakeCollector() as collector:
        lines: list[str] = []
        clock = ManualClock()
        merged = {**valid_env(connector, collector.url), **env}
        options = StartOptions(
            env={name: value for name, value in merged.items() if value is not None},
            write_line=lines.append,
            now=clock,
            port=0,
        )
        yield Harness(collector, clock, lines, options)


@contextlib.asynccontextmanager
async def started(connector: Connector, **env: str | None) -> AsyncIterator[Harness]:
    async with prepared(connector, **env) as harness:
        harness.server = await start_server(connector, harness.options)
        try:
            yield harness
        finally:
            await harness.server.close()


def headers(authorization: str | None = f"Bearer {TOKEN}") -> dict[str, str]:
    common = {"content-type": "application/json", "accept": "application/json, text/event-stream"}
    return common if authorization is None else {**common, "authorization": authorization}


def raw_call(tool: str, arguments: Mapping[str, Json]) -> dict[str, Json]:
    params: dict[str, Json] = {"name": tool, "arguments": arguments}
    return {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": params}


async def post(
    url: str,
    *,
    json: Mapping[str, Json] | None = None,
    content: bytes | AsyncIterator[bytes] | None = None,
    with_headers: Mapping[str, str] | None = None,
) -> httpx2.Response:
    async with httpx2.AsyncClient(trust_env=False) as client:
        used = headers() if with_headers is None else with_headers
        return await client.post(url, json=json, content=content, headers=used)


@contextlib.asynccontextmanager
async def official_client(url: str, mode: str) -> AsyncIterator[Client]:
    async with (
        httpx2.AsyncClient(headers={"authorization": f"Bearer {TOKEN}"}, trust_env=False) as http,
        Client(streamable_http_client(url, http_client=http), mode=mode) as client,
    ):
        yield client
