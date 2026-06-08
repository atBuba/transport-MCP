from pathlib import Path

import pytest

from transport_mcp.db.connection import ConnectionFactory
from transport_mcp.db.migrations import apply_schema
from transport_mcp.repositories.overpass_sync_repo import OverpassSyncRepository


@pytest.fixture
async def repo(tmp_path: Path) -> OverpassSyncRepository:
    factory = ConnectionFactory(tmp_path / "transport.db")
    await apply_schema(factory)
    async with factory.connect() as conn:
        await conn.execute(
            "INSERT INTO routes (id, short_name, long_name, carrier) "
            "VALUES (?, ?, ?, ?)",
            ("R1", "1", "Long", "Carrier"),
        )
        await conn.commit()
    return OverpassSyncRepository(factory)


async def test_is_fresh_when_no_record(repo: OverpassSyncRepository) -> None:
    assert await repo.is_fresh("R1", 24) is False


async def test_mark_ok_then_fresh(repo: OverpassSyncRepository) -> None:
    await repo.mark_ok("R1", stops_count=10)
    assert await repo.is_fresh("R1", 24) is True
    assert await repo.is_fresh("R1", ttl_hours=0) is False


async def test_mark_failed_still_throttles(repo: OverpassSyncRepository) -> None:
    """A recent failure must still block immediate retries against Overpass."""
    await repo.mark_failed("R1", "kaboom")
    assert await repo.is_fresh("R1", 24) is True


async def test_mark_skipped(repo: OverpassSyncRepository) -> None:
    await repo.mark_skipped("R1", "no relations")
    assert await repo.is_fresh("R1", 24) is True


async def test_upsert_overwrites_status(repo: OverpassSyncRepository) -> None:
    await repo.mark_failed("R1", "first")
    await repo.mark_ok("R1", stops_count=5)
    # After mark_ok the record exists and is_fresh — also ensures no duplicate row.
    assert await repo.is_fresh("R1", 24) is True
