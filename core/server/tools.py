"""Runs a tool call: events, validation, gate, then the connector's code."""

import asyncio
import json
import re
import uuid
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

import mcp_types as types
from mcp.server.context import ServerRequestContext
from mcp.server.lowlevel import Server
from pydantic import ValidationError

from core.observability.events import EventLog
from core.observability.exporter import Clock
from core.observability.gate import Gate
from core.server.manifest import ERROR_MESSAGES, Connector, ErrorCode, Json, Tool, ToolContext, ToolError

_CLASS_NAME = re.compile(r"[A-Za-z]{1,40}")


@dataclass(frozen=True, slots=True)
class ToolRuntime:
    connector: Connector
    config: Mapping[str, str]
    gate: Gate
    log: EventLog
    now: Clock


def _text(value: Json, *, is_error: bool = False) -> types.CallToolResult:
    text = json.dumps(value, ensure_ascii=False, allow_nan=False)
    return types.CallToolResult(content=[types.TextContent(type="text", text=text)], is_error=is_error)


def _failure(code: ErrorCode, fields: list[str] | None = None) -> types.CallToolResult:
    error: dict[str, Json] = {"code": code.value, "message": ERROR_MESSAGES[code]}
    if fields:
        error["fields"] = fields
    return _text({"error": error}, is_error=True)


def _refused_fields(tool: Tool[Any], error: ValidationError) -> list[str]:
    """Names of the declared fields that were refused. A name invented by the client is not repeated."""
    first = {str(detail["loc"][0]) if detail["loc"] else "" for detail in error.errors(include_input=False)}
    known = first & tool.input.model_fields.keys()
    return sorted(known) + (["(unknown field)"] if first - known else [])


def _class_name(error: Exception) -> str:
    """Class names are safe to log; messages are not."""
    name = type(error).__name__
    return name if _CLASS_NAME.fullmatch(name) else "unknown"


async def call_tool(
    runtime: ToolRuntime, tool: Tool[Any], arguments: Mapping[str, Any] | None
) -> types.CallToolResult:
    call = {"tool": tool.name, "request_id": str(uuid.uuid4())}
    started_at = runtime.now()

    def completed(outcome: str, **fields: str) -> None:
        duration_ms = round((runtime.now() - started_at) * 1000)
        runtime.log("tool_completed", **call, duration_ms=duration_ms, outcome=outcome, **fields)

    runtime.log("tool_called", **call)
    try:
        # Strict here too, whatever a model declares. As JSON, because strict mode accepts a date or an
        # enumeration written as text only when it comes from JSON.
        try:
            given = tool.input.model_validate_json(json.dumps(arguments or {}), strict=True)
        except ValidationError as error:
            completed("error", code=ErrorCode.INVALID_INPUT)
            return _failure(ErrorCode.INVALID_INPUT, _refused_fields(tool, error))
        # Checked again here, with nothing asynchronous before the connector's code: the gate may have
        # closed since the request was admitted (ADR-0013, invariant 2).
        if not runtime.gate.is_open():
            raise ToolError(ErrorCode.OBSERVABILITY_UNAVAILABLE)
        result = _text(await tool.run(given, ToolContext(config=runtime.config)))
    except ToolError as error:
        completed("error", code=error.code)
        return _failure(error.code)
    except asyncio.CancelledError:
        completed("cancelled")
        raise
    except Exception as error:  # noqa: BLE001 - its text must not reach the client or a log
        completed("error", code=ErrorCode.INTERNAL, error_type=_class_name(error))
        return _failure(ErrorCode.INTERNAL)
    completed("ok")
    return result


def _describe(tool: Tool[Any]) -> types.Tool:
    return types.Tool(
        name=tool.name,
        title=tool.title,
        description=tool.description,
        input_schema=tool.input.model_json_schema(),
        annotations=types.ToolAnnotations(title=tool.title, read_only_hint=True, destructive_hint=False),
    )


def create_mcp_server(runtime: ToolRuntime) -> Server[Any]:
    connector = runtime.connector
    tools = {tool.name: tool for tool in connector.tools}
    listed = types.ListToolsResult(tools=[_describe(tool) for tool in connector.tools])

    async def list_tools(
        _context: ServerRequestContext[Any], _params: types.PaginatedRequestParams | None
    ) -> types.ListToolsResult:
        return listed

    async def call(
        _context: ServerRequestContext[Any], params: types.CallToolRequestParams
    ) -> types.CallToolResult:
        tool = tools.get(params.name)
        if tool is None:
            return _failure(ErrorCode.UNKNOWN_TOOL)
        return await call_tool(runtime, tool, params.arguments)

    return Server(
        f"mcp-{connector.name}", version=connector.version, on_list_tools=list_tools, on_call_tool=call
    )
