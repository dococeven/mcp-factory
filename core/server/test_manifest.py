import datetime
from dataclasses import replace
from typing import Any, cast

import pytest
from pydantic import BaseModel, ConfigDict

from core.config.load import ConfigKey
from core.server.manifest import (
    ERROR_MESSAGES,
    Connector,
    ErrorCode,
    Tool,
    ToolInput,
    connector_problems,
    is_strict,
)
from core.testing.connector import echo, sample


class Loose(BaseModel):
    x: int


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")
    x: int


class LooseList(ToolInput):
    items: list[Loose]


class LooseChoice(ToolInput):
    item: Strict | Loose


class FreeDict(ToolInput):
    item: dict[str, int]


class Anything(ToolInput):
    item: Any


class Nested(ToolInput):
    items: list[Strict]
    pair: tuple[Strict, int]
    maybe: Strict | None
    day: datetime.date
    # Names that also mean something in a JSON Schema.
    properties: int
    type: str


def with_tool(**changes: Any) -> Connector:  # noqa: ANN401
    return replace(sample, tools=(replace(echo, **changes),))


def test_the_sample_is_valid() -> None:
    assert connector_problems(sample) == []


@pytest.mark.parametrize(
    ("connector", "problem"),
    [
        (replace(sample, name="Bad-name"), "connector_name_invalid"),
        (replace(sample, tools=()), "connector_without_tool"),
        (replace(sample, tools=(echo, echo)), "tool_name_duplicated"),
        (
            replace(sample, config=(ConfigKey("AUTH_TOKEN", secret=True),)),
            "config_key_without_connector_prefix",
        ),
        (replace(sample, config=(ConfigKey("SAMPLE_a", secret=True),)), "config_key_invalid"),
        (replace(sample, config=(ConfigKey("SAMPLE_A", secret=True),) * 2), "config_key_duplicated"),
        (with_tool(name="other_echo"), "tool_name_without_connector_prefix"),
        (with_tool(name="sample_Echo"), "tool_name_has_invalid_characters"),
        (with_tool(name="sample_" + "x" * 58), "tool_name_too_long"),
        (with_tool(title=" "), "tool_title_missing"),
        (with_tool(description=""), "tool_description_missing"),
        (with_tool(read_only=False), "tool_not_read_only"),
        (with_tool(input=Strict, example={"x": 1}), "tool_input_not_strict"),
        (with_tool(input=FreeDict, example={"item": {}}), "tool_input_not_strict"),
        (with_tool(example={"text": 1}), "tool_example_invalid"),
        (with_tool(example={"text": "a", "times": "2"}), "tool_example_invalid"),
    ],
)
def test_refuses(connector: Connector, problem: str) -> None:
    assert problem in connector_problems(connector)


@pytest.mark.parametrize("model", [Loose, LooseList, LooseChoice, FreeDict, Anything])
def test_a_schema_that_accepts_unknown_fields_is_not_strict(model: type[BaseModel]) -> None:
    assert not is_strict(model.model_json_schema())


@pytest.mark.parametrize("model", [Strict, Nested])
def test_a_schema_closed_at_every_level_is_strict(model: type[BaseModel]) -> None:
    assert is_strict(model.model_json_schema())


def test_a_tool_that_loosens_its_input_is_refused() -> None:
    class Loosened(ToolInput):
        model_config = ConfigDict(extra="allow")

    tool: Tool[Any] = replace(cast(Any, echo), input=Loosened, example={})
    assert "tool_input_not_strict" in connector_problems(replace(sample, tools=(tool,)))


def test_an_example_is_checked_as_json() -> None:
    class DayInput(ToolInput):
        day: datetime.date

    tool: Tool[Any] = replace(cast(Any, echo), input=DayInput, example={"day": "2026-12-24"})
    assert connector_problems(replace(sample, tools=(tool,))) == []


def test_every_error_code_has_a_message() -> None:
    assert ERROR_MESSAGES.keys() == set(ErrorCode)
