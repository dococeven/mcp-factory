"""The rules every connector obeys, checked through real HTTP (ADR-0014, invariant 6).

A test module subclasses `ConnectorContract` and provides the `connector` fixture.
"""

import asyncio
import json
from collections.abc import AsyncIterator
from dataclasses import replace

import httpx2
import pytest

from core.config.load import ConfigError
from core.server.manifest import Connector, Json, connector_problems
from core.server.start import StartupError, start_server
from core.testing.collector import ACCEPTED, INVALID_REPLIES, SILENT, Received, Reply
from core.testing.harness import (
    GRACE_S,
    HEADER_SECRET,
    MODES,
    TOKEN,
    Harness,
    connector_values,
    headers,
    official_client,
    post,
    prepared,
    raw_call,
    spy_on,
    started,
)

ALWAYS_REQUIRED = (
    "AUTH_MODE",
    "AUTH_TOKEN",
    "PUBLIC_BASE_URL",
    "OTEL_EXPORTER_OTLP_ENDPOINT",
    "OBS_STARTUP_TIMEOUT_S",
    "OBS_FAIL_CLOSED_AFTER_S",
    "BUILD_SHA",
)


def first_call(connector: Connector) -> dict[str, Json]:
    return raw_call(connector.tools[0].name, connector.tools[0].example)


class ConnectorContract:
    def test_declaration_is_valid(self, connector: Connector) -> None:
        assert connector_problems(connector) == []

    async def test_refuses_to_start_without_a_required_variable(self, connector: Connector) -> None:
        for name in (*ALWAYS_REQUIRED, *(key.name for key in connector.config)):
            async with prepared(connector, **{name: None}) as harness:
                with pytest.raises(ConfigError) as caught:
                    await start_server(connector, harness.options)
                assert [problem.variable for problem in caught.value.problems] == [name]
                assert harness.collector.received == []

    @pytest.mark.parametrize(
        "reply", [INVALID_REPLIES["unauthorized_401"], INVALID_REPLIES["one_rejected"], SILENT]
    )
    async def test_serves_nothing_and_stops_when_server_started_is_not_confirmed(
        self, connector: Connector, reply: Reply
    ) -> None:
        spy = spy_on(connector)
        async with prepared(spy.connector) as harness:
            probes: list[asyncio.Task[list[int]]] = []

            async def probe(port: int) -> list[int]:
                url = f"http://127.0.0.1:{port}"
                call = await post(f"{url}/mcp", json=first_call(connector))
                async with httpx2.AsyncClient(trust_env=False) as client:
                    return [call.status_code, (await client.get(f"{url}/healthz")).status_code]

            async def answer(received: Received) -> Reply:
                if "server_started" not in received.names:
                    return ACCEPTED
                # Answered only after both requests, which must find the gate closed.
                await asyncio.wait(probes)
                return reply

            harness.collector.reply = answer
            options = replace(
                harness.options, on_listening=lambda port: probes.append(asyncio.create_task(probe(port)))
            )
            with pytest.raises(StartupError, match="observability_not_confirmed"):
                await start_server(spy.connector, options)
            assert probes[0].result() == [503, 503]
            assert spy.calls == []

    @pytest.mark.parametrize("authorization", [None, f"Bearer {TOKEN}x", f"Basic {TOKEN}"])
    async def test_answers_401_without_detail(self, connector: Connector, authorization: str | None) -> None:
        spy = spy_on(connector)
        async with started(spy.connector) as harness:
            answer = await post(harness.url, json=first_call(connector), with_headers=headers(authorization))
            assert (answer.status_code, answer.headers["www-authenticate"], answer.text) == (
                401,
                "Bearer",
                "",
            )
            assert spy.calls == []

    @pytest.mark.parametrize("mode", MODES)
    async def test_lists_read_only_tools_with_strict_schemas(self, connector: Connector, mode: str) -> None:
        async with started(connector) as harness, official_client(harness.url, mode) as client:
            tools = (await client.list_tools()).tools
        assert [tool.name for tool in tools] == [tool.name for tool in connector.tools]
        for tool in tools:
            assert tool.title
            assert tool.annotations is not None
            assert tool.annotations.read_only_hint is True
            assert tool.input_schema["additionalProperties"] is False

    @pytest.mark.parametrize("mode", MODES)
    async def test_calls_every_tool_with_both_events(self, connector: Connector, mode: str) -> None:
        async with started(connector) as harness:
            async with official_client(harness.url, mode) as client:
                for tool in connector.tools:
                    result = await client.call_tool(tool.name, dict(tool.example))
                    assert not result.is_error
            await harness.running.heartbeat()
            for name in ("tool_called", "tool_completed"):
                assert harness.collector.names().count(name) == len(connector.tools)

    @pytest.mark.parametrize("mode", MODES)
    async def test_refuses_an_unknown_input_field_with_both_events(
        self, connector: Connector, mode: str
    ) -> None:
        spy = spy_on(connector)
        tool = connector.tools[0]
        async with started(spy.connector) as harness:
            async with official_client(harness.url, mode) as client:
                result = await client.call_tool(tool.name, {**tool.example, "not_a_field": 1})
            assert result.is_error
            assert spy.calls == []
            assert len(harness.events("tool_called")) == 1
            assert "outcome=error code=invalid_input" in harness.events("tool_completed")[0]

    async def test_stops_when_exports_fail_for_too_long_and_resumes(self, connector: Connector) -> None:
        spy = spy_on(connector)
        async with started(spy.connector) as harness:
            harness.collector.reply = lambda _: INVALID_REPLIES["unauthorized_401"]
            harness.clock.advance(GRACE_S)
            assert (await post(harness.url, json=first_call(connector))).status_code == 503
            await harness.running.heartbeat()
            assert spy.calls == []
            assert len(harness.events("export_degraded")) == 1

            harness.collector.reply = lambda _: ACCEPTED
            await harness.running.heartbeat()
            assert (await post(harness.url, json=first_call(connector))).status_code == 200
            assert len(spy.calls) == 1
            assert len(harness.events("export_recovered")) == 1

    async def test_runs_no_tool_when_the_gate_closes_after_admission(self, connector: Connector) -> None:
        spy = spy_on(connector)
        body = json.dumps(first_call(connector)).encode()

        async with started(spy.connector) as harness:

            async def in_two_parts() -> AsyncIterator[bytes]:
                reads = harness.clock.reads
                yield body[:20]
                # The gate reads the clock on admission; the body is still incomplete.
                while harness.clock.reads == reads:  # noqa: ASYNC110
                    await asyncio.sleep(0.005)
                harness.clock.advance(GRACE_S)
                yield body[20:]

            answer = await post(harness.url, content=in_two_parts())
            assert "observability_unavailable" in answer.text
            assert spy.calls == []

            await harness.running.heartbeat()
            assert (await post(harness.url, content=body)).status_code == 200
            assert len(spy.calls) == 1

    async def test_never_shows_a_secret(self, connector: Connector) -> None:
        secrets = [connector_values(connector)[key.name] for key in connector.config if key.secret]
        markers = [TOKEN, HEADER_SECRET, *secrets]

        def fail() -> Json:
            raise ValueError(f"upstream said {' '.join(markers)}")

        spy = spy_on(connector, fail)
        async with started(spy.connector) as harness:
            answer = await post(harness.url, json=first_call(connector))
            malformed = await post(harness.url, content=f'{{"broken": "{TOKEN}'.encode())
            await harness.running.heartbeat()
            assert "internal" in answer.text
            assert len(spy.calls) == 1
            assert harness.collector.received[0].authorization == f"Bearer {HEADER_SECRET}"
            shown = seen_outside(harness) + answer.text + malformed.text
            assert [marker for marker in markers if marker in shown] == []


def seen_outside(harness: Harness) -> str:
    exported = b"\n".join(each.raw for each in harness.collector.received).decode("utf-8", "replace")
    return "\n".join([*harness.lines, exported])
