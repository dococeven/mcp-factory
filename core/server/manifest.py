"""What a connector declares, and the checks made on it before anything starts."""

import json
import re
from collections.abc import Awaitable, Callable, Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, ValidationError

from core.config.load import ConfigKey

type Json = str | int | float | bool | Sequence[Json] | Mapping[str, Json] | None
type JsonSchema = Mapping[str, Any]

MAX_TOOL_NAME_LENGTH = 64
_CONNECTOR_NAME = re.compile(r"[a-z][a-z0-9]{1,30}")
_TOOL_NAME = re.compile(r"[a-z0-9_]+")
_CONFIG_NAME = re.compile(r"[A-Z0-9_]+")


class ToolInput(BaseModel):
    """Base of every tool input: unknown fields are refused. The core adds strict mode at each
    validation (ADR-0018)."""

    model_config = ConfigDict(extra="forbid", frozen=True)


class ErrorCode(StrEnum):
    """The closed list of failures a client may see."""

    INVALID_INPUT = "invalid_input"
    UNKNOWN_TOOL = "unknown_tool"
    OBSERVABILITY_UNAVAILABLE = "observability_unavailable"
    INTERNAL = "internal"


# The only texts sent to the client about a failure. A connector chooses a code, never a text, so an
# upstream answer or a secret cannot reach the client this way.
ERROR_MESSAGES: Mapping[ErrorCode, str] = {
    ErrorCode.INVALID_INPUT: "The input does not match the schema of the tool.",
    ErrorCode.UNKNOWN_TOOL: "This server has no tool with that name.",
    ErrorCode.OBSERVABILITY_UNAVAILABLE: "The observability export is failing. Try again later.",
    ErrorCode.INTERNAL: "The tool failed unexpectedly.",
}


class ToolError(Exception):
    """An expected failure, raised by a tool."""

    def __init__(self, code: ErrorCode) -> None:
        super().__init__(code.value)
        self.code = code


@dataclass(frozen=True, slots=True)
class ToolContext:
    # The keys declared by the connector, and nothing else.
    config: Mapping[str, str]


@dataclass(frozen=True, slots=True, kw_only=True)
class Tool[I: ToolInput]:
    name: str
    title: str
    description: str
    read_only: bool
    input: type[I]
    # A valid input, used by the contract tests.
    example: Mapping[str, Json]
    run: Callable[[I, ToolContext], Awaitable[Json]]


@dataclass(frozen=True, slots=True, kw_only=True)
class Connector:
    name: str
    version: str
    upstream_access: Literal["none", "read_only", "read_write"]
    upstream_hosts: tuple[str, ...]
    config: tuple[ConfigKey, ...]
    tools: tuple[Tool[Any], ...]


def is_strict(schema: JsonSchema) -> bool:
    """Whether every object described by this JSON Schema refuses unknown fields, at every level."""
    typed = {"type", "$ref", "anyOf", "oneOf", "allOf", "enum", "const"}
    if not typed & schema.keys():
        return False
    if schema.get("type") == "object" and schema.get("additionalProperties") is not False:
        return False
    children: list[JsonSchema] = [
        *schema.get("properties", {}).values(),
        *schema.get("$defs", {}).values(),
        *(child for name in ("anyOf", "oneOf", "allOf", "prefixItems") for child in schema.get(name, [])),
    ]
    if schema.get("type") == "array" and "prefixItems" not in schema:
        children.append(schema.get("items", {}))
    return all(is_strict(child) for child in children)


def _tool_problems(connector: Connector, tool: Tool[Any]) -> list[str]:
    checks = {
        "tool_name_without_connector_prefix": tool.name.startswith(f"{connector.name}_"),
        "tool_name_has_invalid_characters": _TOOL_NAME.fullmatch(tool.name) is not None,
        "tool_name_too_long": len(tool.name) <= MAX_TOOL_NAME_LENGTH,
        "tool_title_missing": bool(tool.title.strip()),
        "tool_description_missing": bool(tool.description.strip()),
        "tool_not_read_only": tool.read_only is True,
        "tool_input_not_strict": issubclass(tool.input, ToolInput)
        and is_strict(tool.input.model_json_schema()),
    }
    problems = [problem for problem, passed in checks.items() if not passed]
    try:
        tool.input.model_validate_json(json.dumps(tool.example), strict=True)
    except ValidationError:
        problems.append("tool_example_invalid")
    return problems


def connector_problems(connector: Connector) -> list[str]:
    """Every reason not to serve this connector; identifiers only."""
    prefix = f"{connector.name.upper()}_"
    tool_names = [tool.name for tool in connector.tools]
    key_names = [key.name for key in connector.config]
    checks = {
        "connector_name_invalid": _CONNECTOR_NAME.fullmatch(connector.name) is not None,
        "connector_without_tool": bool(connector.tools),
        "tool_name_duplicated": len(set(tool_names)) == len(tool_names),
        # The prefix also keeps a connector from asking for a variable of the core.
        "config_key_without_connector_prefix": all(name.startswith(prefix) for name in key_names),
        "config_key_invalid": all(_CONFIG_NAME.fullmatch(name) for name in key_names),
        "config_key_duplicated": len(set(key_names)) == len(key_names),
    }
    problems = [problem for problem, passed in checks.items() if not passed]
    for tool in connector.tools:
        problems.extend(_tool_problems(connector, tool))
    return problems
