-- Schema for docker compose (db/init.sql is mounted into
-- /docker-entrypoint-initdb.d) and for production via db/setup.cgi.
-- Idempotent: safe to run multiple times. Table names match
-- FLASK_TABLE_NAME in .env; adjust if your table is named differently.
-- NOTE: CREATE TABLE IF NOT EXISTS does not add missing columns or
-- constraints to existing tables - schema changes need ALTER TABLE.

CREATE TABLE IF NOT EXISTS contacts_berlin_lang (
    id SERIAL PRIMARY KEY,
    de TEXT NOT NULL,
    en TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS contacts_berlin (
    id SERIAL PRIMARY KEY,
    name INTEGER NOT NULL REFERENCES contacts_berlin_lang(id),
    short_description INTEGER REFERENCES contacts_berlin_lang(id),
    description INTEGER REFERENCES contacts_berlin_lang(id),
    resources INTEGER REFERENCES contacts_berlin_lang(id),
    base_address INTEGER REFERENCES contacts_berlin_lang(id),
    addresses INTEGER REFERENCES contacts_berlin_lang(id),
    contact INTEGER REFERENCES contacts_berlin_lang(id),
    cached_events INTEGER REFERENCES contacts_berlin_lang(id),
    osm_cached_info INTEGER REFERENCES contacts_berlin_lang(id),
    is_group BOOLEAN,
    is_location BOOLEAN,
    is_media BOOLEAN,
    email TEXT,
    geo_coord VARCHAR(16),
    state TEXT NOT NULL,
    published BOOLEAN NOT NULL DEFAULT FALSE,
    radar_group_id INTEGER,
    events_cached_at TIMESTAMP,
    osm_node_id INTEGER,
    osm_cached_json TEXT,
    osm_cached_at TIMESTAMP
);
