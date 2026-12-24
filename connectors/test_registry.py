import pytest

from connectors.registry import REGISTRY
from core.server.manifest import Connector
from core.testing.contract import ConnectorContract


@pytest.fixture(params=sorted(REGISTRY))
def connector(request: pytest.FixtureRequest) -> Connector:
    return REGISTRY[request.param]()


class TestRegisteredConnector(ConnectorContract):
    def test_registry_name_is_the_connector_name(
        self, connector: Connector, request: pytest.FixtureRequest
    ) -> None:
        assert request.node.callspec.params["connector"] == connector.name
