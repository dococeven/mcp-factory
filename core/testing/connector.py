"""A connector for the tests of the core, with one tool that has an input and a secret key."""

from core.config.load import ConfigKey
from core.server.manifest import Connector, Json, Tool, ToolContext, ToolInput


class EchoInput(ToolInput):
    text: str
    times: int = 1


async def _echo(given: EchoInput, _context: ToolContext) -> Json:
    return {"echo": [given.text] * given.times}


echo = Tool(
    name="sample_echo",
    title="Echo",
    description="Repeats a text.",
    read_only=True,
    input=EchoInput,
    example={"text": "hello"},
    run=_echo,
)

sample = Connector(
    name="sample",
    version="1.2.3",
    upstream_access="none",
    upstream_hosts=(),
    config=(ConfigKey("SAMPLE_API_KEY", secret=True), ConfigKey("SAMPLE_REGION", secret=False)),
    tools=(echo,),
)
