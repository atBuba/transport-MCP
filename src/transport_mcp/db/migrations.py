from pathlib import Path

import aiosqlite

from transport_mcp.db.connection import ConnectionFactory

SCHEMA_PATH = Path(__file__).parent / "schema.sql"

_STOPS_OPTIONAL_COLUMNS: tuple[tuple[str, str], ...] = (
    ("wheelchair", "TEXT"),
    ("shelter", "TEXT"),
    ("bench", "TEXT"),
)


async def apply_schema(factory: ConnectionFactory) -> None:
    """Idempotently applies the SQL schema to the database."""
    sql = SCHEMA_PATH.read_text(encoding="utf-8")
    async with factory.connect() as conn:
        await conn.executescript(sql)
        await _apply_stops_alters(conn)
        await conn.commit()


async def _apply_stops_alters(conn: aiosqlite.Connection) -> None:
    """Adds optional metadata columns to ``stops`` when an old DB lacks them.

    SQLite has no ``ADD COLUMN IF NOT EXISTS``; we read ``PRAGMA table_info``
    and add only the columns that are missing.
    """
    cursor = await conn.execute("PRAGMA table_info(stops)")
    rows = await cursor.fetchall()
    await cursor.close()
    existing = {row["name"] for row in rows}
    for column, sql_type in _STOPS_OPTIONAL_COLUMNS:
        if column not in existing:
            await conn.execute(f"ALTER TABLE stops ADD COLUMN {column} {sql_type}")
