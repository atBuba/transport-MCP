PRAGMA foreign_keys = ON;
PRAGMA journal_mode = WAL;

CREATE TABLE IF NOT EXISTS routes (
    id          TEXT PRIMARY KEY,
    short_name  TEXT NOT NULL,
    long_name   TEXT NOT NULL,
    carrier     TEXT NOT NULL,
    source_url  TEXT,
    is_active   INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS stops (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    name       TEXT NOT NULL,
    lat        REAL NOT NULL,
    lon        REAL NOT NULL,
    wheelchair TEXT,
    shelter    TEXT,
    bench      TEXT,
    UNIQUE(name, lat, lon)
);

CREATE INDEX IF NOT EXISTS idx_stops_geo ON stops(lat, lon);

CREATE TABLE IF NOT EXISTS route_stops (
    route_id   TEXT NOT NULL REFERENCES routes(id) ON DELETE CASCADE,
    stop_id    INTEGER NOT NULL REFERENCES stops(id) ON DELETE CASCADE,
    sequence   INTEGER NOT NULL,
    direction  INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (route_id, stop_id, direction)
);

CREATE INDEX IF NOT EXISTS idx_route_stops_route
    ON route_stops(route_id, direction, sequence);

CREATE TABLE IF NOT EXISTS schedule_documents (
    route_id    TEXT PRIMARY KEY REFERENCES routes(id) ON DELETE CASCADE,
    content_md  TEXT NOT NULL,
    fetched_at  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS cache_meta (
    route_id        TEXT PRIMARY KEY REFERENCES routes(id) ON DELETE CASCADE,
    last_fetched_at TEXT NOT NULL,
    status          TEXT NOT NULL,
    error_message   TEXT
);

CREATE TABLE IF NOT EXISTS overpass_sync (
    route_id        TEXT PRIMARY KEY REFERENCES routes(id) ON DELETE CASCADE,
    last_synced_at  TEXT NOT NULL,
    status          TEXT NOT NULL,
    error_message   TEXT,
    stops_count     INTEGER NOT NULL DEFAULT 0
);
