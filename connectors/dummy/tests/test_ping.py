from connectors.dummy.tools.ping import ping
from core.server.manifest import ToolContext


async def test_answers_pong() -> None:
    assert await ping.run(ping.input(), ToolContext(config={})) == {"pong": True}
