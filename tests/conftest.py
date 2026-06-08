"""Test-wide configuration.

Live Overpass calls would make smoke tests flaky and slow, so the
network-driven path is disabled here. Individual unit tests for the
Overpass client re-enable it by injecting their own mocks.
"""

import asyncio
import os

from transport_mcp.config import get_settings
from transport_mcp.db.connection import ConnectionFactory
from transport_mcp.db.migrations import apply_schema

os.environ.setdefault("OVERPASS_ENABLED", "false")


def pytest_configure(config) -> None:
    """Apply pending DB migrations once before any test reads the project DB."""
    settings = get_settings()
    factory = ConnectionFactory(settings.db_path)
    asyncio.run(apply_schema(factory))
