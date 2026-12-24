"""One entry per connector. Each import is inside its function: a process loads one connector only."""

from collections.abc import Callable, Mapping

from core.server.manifest import Connector


def _dummy() -> Connector:
    from connectors.dummy.connector import connector

    return connector


REGISTRY: Mapping[str, Callable[[], Connector]] = {
    "dummy": _dummy,
}
