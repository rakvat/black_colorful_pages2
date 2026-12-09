-- Local development schema for docker compose, ported from the original
-- MySQL schema. Table name matches FLASK_TABLE_NAME in .env.
-- Adjust if your table is named differently.

CREATE TABLE contacts_berlin_lang (
    id SERIAL PRIMARY KEY,
    de TEXT NOT NULL,
    en TEXT NOT NULL
);

CREATE TABLE contacts_berlin (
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
