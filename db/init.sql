-- Schema for docker compose (db/init.sql is mounted into
-- /docker-entrypoint-initdb.d) and for production via db/setup.cgi.
-- The database itself must be created with the ICU 'und' collation
-- (see compose.yaml POSTGRES_INITDB_ARGS) so text sorting matches
-- the old MySQL utf8mb4_unicode_520_ci ordering.
-- Idempotent: safe to run multiple times. Table names match
-- FLASK_TABLE_NAME in .env; adjust if your table is named differently.
-- NOTE: CREATE TABLE IF NOT EXISTS does not add missing columns or
-- constraints to existing tables - schema changes need ALTER TABLE.

CREATE TABLE IF NOT EXISTS contacts_berlin_lang (
    id SERIAL PRIMARY KEY,
    de TEXT COLLATE "unicode" NOT NULL,
    en TEXT COLLATE "unicode" NOT NULL
);

-- The database default collation on Hetzner webhosting cannot be changed,
-- so the lang columns carry the ICU "unicode" collation explicitly to
-- match the old MySQL utf8mb4_unicode_520_ci sort order (collation is
-- per-column in Postgres, no table/DB setting needed). The ALTERs make
-- this work on tables created before the COLLATE clauses existed.
ALTER TABLE contacts_berlin_lang
    ALTER COLUMN de TYPE text COLLATE "unicode",
    ALTER COLUMN en TYPE text COLLATE "unicode";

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
    osm_node_id BIGINT,
    osm_cached_json TEXT,
    osm_cached_at TIMESTAMP
);

-- Trigram indexes speed up the ILIKE '%...%' search in persistence.py.
-- Requires the pg_trgm extension (activate it in the Hetzner panel first);
-- kept at the end so a missing extension cannot block table creation.
CREATE EXTENSION IF NOT EXISTS pg_trgm;
CREATE INDEX IF NOT EXISTS contacts_berlin_lang_de_trgm
    ON contacts_berlin_lang USING gin (de gin_trgm_ops);
CREATE INDEX IF NOT EXISTS contacts_berlin_lang_en_trgm
    ON contacts_berlin_lang USING gin (en gin_trgm_ops);
