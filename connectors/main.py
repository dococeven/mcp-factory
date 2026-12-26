"""Entry point of the process: serves the connector named by CONNECTOR."""

import os
import sys

from connectors.registry import REGISTRY
from core.server.start import refuse_start, run_connector


def main() -> int:
    load = REGISTRY.get(os.environ.get("CONNECTOR", ""))
    if load is None:
        return refuse_start("CONNECTOR_missing_or_unknown")
    return run_connector(load())


if __name__ == "__main__":
    sys.exit(main())
