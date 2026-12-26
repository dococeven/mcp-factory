"""The contract suite itself, on a connector that has an input and a secret key."""

import pytest

from core.server.manifest import Connector
from core.testing.connector import sample
from core.testing.contract import ConnectorContract


@pytest.fixture
def connector() -> Connector:
    return sample


class TestSampleConnector(ConnectorContract):
    pass
