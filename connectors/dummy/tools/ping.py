from core.server.manifest import Json, Tool, ToolContext, ToolInput


class PingInput(ToolInput):
    pass


async def _run(_input: PingInput, _context: ToolContext) -> Json:
    return {"pong": True}


ping = Tool(
    name="dummy_ping",
    title="Ping",
    description="Answers pong. Checks that Claude reaches the server; reads nothing.",
    read_only=True,
    input=PingInput,
    example={},
    run=_run,
)
