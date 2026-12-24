from connectors.dummy.tools.ping import ping
from core.server.manifest import Connector

connector = Connector(
    name="dummy",
    version="0.1.0",
    upstream_access="none",
    upstream_hosts=(),
    config=(),
    tools=(ping,),
)
