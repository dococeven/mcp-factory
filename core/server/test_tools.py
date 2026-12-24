import asyncio
import datetime
import json
from collections.abc import Mapping
from dataclasses import replace
from typing import Any, cast

import mcp_types as types
import pytest
from pydantic import ConfigDict, Field

from core.observability.events import EventLog
from core.observability.exporter import ExportOutcome
from core.observability.gate import STARTUP_EVENT, Gate
from core.server.manifest import ERROR_MESSAGES, ErrorCode, Json, Tool, ToolContext, ToolError, ToolInput
from core.server.tools import ToolRuntime, call_tool
from core.testing.connector import EchoInput, echo, sample
from core.testing.harness import ManualClock

SECRET = "upstream-secret-text"  # noqa: S105  # pragma: allowlist secret


class Recorder:
    def __init__(self) -> None:
        self.events: list[tuple[str, dict[str, object]]] = []

    def __call__(self, name: str, **fields: object) -> bool:
        self.events.append((name, fields))
        return True


def runtime(*, is_open: bool = True) -> tuple[ToolRuntime, Recorder, ManualClock]:
    clock, recorder = ManualClock(), Recorder()
    gate = Gate(30, clock)
    if is_open:
        gate.record(ExportOutcome(True, frozenset({STARTUP_EVENT}), clock()))
    config = {"SAMPLE_REGION": "eu"}
    return ToolRuntime(sample, config, gate, cast(EventLog, recorder), clock), recorder, clock


def content(result: types.CallToolResult) -> Any:  # noqa: ANN401
    [item] = result.content
    assert isinstance(item, types.TextContent)
    return json.loads(item.text)


def tool_that(run: Any) -> Tool[Any]:  # noqa: ANN401
    return replace(echo, run=run)


async def test_runs_the_tool_and_emits_both_events() -> None:
    used, recorder, clock = runtime()

    async def run(given: EchoInput, context: ToolContext) -> Json:
        clock.advance(0.25)
        return {"text": given.text, "region": context.config["SAMPLE_REGION"]}

    result = await call_tool(used, tool_that(run), {"text": "é"})
    assert (result.is_error, content(result)) == (False, {"text": "é", "region": "eu"})
    [(first, called), (second, completed)] = recorder.events
    assert (first, second) == ("tool_called", "tool_completed")
    assert called.keys() == {"tool", "request_id"}
    assert completed == {**called, "duration_ms": 250, "outcome": "ok"}


@pytest.mark.parametrize(
    ("arguments", "fields"),
    [
        (None, ["text"]),
        ({"text": 1}, ["text"]),
        ({"text": "a", "times": "2"}, ["times"]),
        ({"text": "a", SECRET: 1}, ["(unknown field)"]),
    ],
)
async def test_refuses_an_invalid_input(arguments: Mapping[str, Any] | None, fields: list[str]) -> None:
    used, recorder, _ = runtime()
    result = await call_tool(used, echo, arguments)
    error = {"code": "invalid_input", "message": ERROR_MESSAGES[ErrorCode.INVALID_INPUT], "fields": fields}
    assert (result.is_error, content(result)) == (True, {"error": error})
    assert (recorder.events[1][1]["outcome"], recorder.events[1][1]["code"]) == ("error", "invalid_input")
    assert SECRET not in f"{result} {recorder.events}"


async def test_accepts_a_date_written_as_json_text() -> None:
    class DayInput(ToolInput):
        day: datetime.date

    async def run(given: DayInput, _context: ToolContext) -> Json:
        return given.day.year

    tool: Tool[Any] = replace(cast(Any, echo), input=DayInput, run=run)
    assert content(await call_tool(runtime()[0], tool, {"day": "2026-12-24"})) == 2026


async def test_stays_strict_when_a_model_is_not() -> None:
    class Lenient(ToolInput):
        model_config = ConfigDict(strict=False)
        count: int = Field(strict=False)

    async def run(given: Lenient, _context: ToolContext) -> Json:
        return given.count

    tool: Tool[Any] = replace(cast(Any, echo), input=Lenient, run=run)
    assert content(await call_tool(runtime()[0], tool, {"count": "2"}))["error"]["fields"] == ["count"]


async def test_runs_nothing_when_the_gate_is_closed() -> None:
    used, recorder, _ = runtime(is_open=False)

    async def run(*_: object) -> Json:
        pytest.fail("the tool ran")

    result = await call_tool(used, tool_that(run), {"text": "a"})
    assert content(result)["error"]["code"] == "observability_unavailable"
    assert recorder.events[1][1]["code"] == "observability_unavailable"


@pytest.mark.parametrize("code", ErrorCode)
async def test_the_core_chooses_the_text_of_an_expected_error(code: ErrorCode) -> None:
    async def run(*_: object) -> Json:
        raise ToolError(code) from ValueError(SECRET)

    result = await call_tool(runtime()[0], tool_that(run), {"text": "a"})
    assert content(result) == {"error": {"code": code.value, "message": ERROR_MESSAGES[code]}}


async def test_shows_nothing_of_an_unexpected_error() -> None:
    async def raises(*_: object) -> Json:
        raise KeyError(SECRET)

    async def invalid(*_: object) -> Json:
        EchoInput.model_validate({"text": 1, SECRET: 2})
        return None

    async def not_json(*_: object) -> Json:
        return float("nan")

    for run, error_type in ((raises, "KeyError"), (invalid, "ValidationError"), (not_json, "ValueError")):
        used, recorder, _ = runtime()
        result = await call_tool(used, tool_that(run), {"text": "a"})
        assert content(result)["error"]["code"] == "internal"
        assert recorder.events[1][1]["error_type"] == error_type
        assert SECRET not in f"{result} {recorder.events}"


async def test_a_cancelled_call_also_has_both_events() -> None:
    used, recorder, _ = runtime()

    async def run(*_: object) -> Json:
        await asyncio.Event().wait()
        return None

    call = asyncio.create_task(call_tool(used, tool_that(run), {"text": "a"}))
    await asyncio.sleep(0)
    call.cancel()
    with pytest.raises(asyncio.CancelledError):
        await call
    assert [name for name, _ in recorder.events] == ["tool_called", "tool_completed"]
    assert recorder.events[1][1]["outcome"] == "cancelled"
