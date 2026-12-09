from contextlib import contextmanager
from datetime import datetime, timedelta
from typing import Any

import psycopg

from constants import (
    CACHED_LANG_COLUMNS,
    LANG_COLUMNS,
    LANGUAGES,
    OTHER_COLUMNS,
    OTHER_COLUMNS_FULL,
)
from model import Contact, ContactForOrganize, Filter


class DBContact:
    EVENT_CACHE_VALID_FOR = 6  # hours
    OSM_CACHE_VALID_FOR = 240  # hours = 10 days

    def __init__(self, conninfo: str | dict[str, Any], table_name: str):
        self.conninfo = conninfo
        self.table_name = table_name

    @contextmanager
    def _connect(self):
        with psycopg.connect(self.conninfo) as conn:
            yield conn

    def contacts(self, filter: Filter, lang: str) -> list[Contact]:
        query, params = self._build_query(filter, lang)
        with self._connect() as conn, conn.cursor() as cursor:
            cursor.execute(query, params)
            return [Contact(*row) for row in cursor.fetchall()]

    def contacts_for_organize(self, filter: Filter) -> list[ContactForOrganize]:
        query, params = self._build_organize_query(filter)
        with self._connect() as conn, conn.cursor() as cursor:
            cursor.execute(query, params)
            return [
                ContactForOrganize.from_database_row(*row)
                for row in cursor.fetchall()
            ]

    def _build_query(self, filter: Filter, lang: str) -> tuple[str, list[Any]]:
        lang_columns_select = ", ".join(
            [f"L{name}.{lang} AS {name}" for name in LANG_COLUMNS]
        )
        other_colmuns_select = ", ".join(OTHER_COLUMNS)
        join = " ".join(
            [
                f"LEFT JOIN {self.table_name}_lang L{name} ON L{name}.id = {name}"
                for name in LANG_COLUMNS
            ]
        )
        where, params = self._get_filter_query(filter, lang, only_published=True)
        return (
            f"""SELECT Main.id, {lang_columns_select}, {other_colmuns_select}
            FROM {self.table_name} Main {join}
            {where}
            ORDER BY name;""",
            params,
        )

    def _build_organize_query(self, filter: Filter) -> tuple[str, list[Any]]:
        lang_colums_select = ", ".join(
            [
                f"L{name}.{lang} AS {name}_{lang}"
                for lang in LANGUAGES
                for name in LANG_COLUMNS
            ]
        )
        other_colmuns_select = ", ".join(
            [f"Main.{column}" for column in OTHER_COLUMNS_FULL]
        )
        join = " ".join(
            [
                f"LEFT JOIN {self.table_name}_lang L{name} ON L{name}.id = {name}"
                for name in LANG_COLUMNS
            ]
        )
        where, params = self._get_filter_query(filter, only_published=False)
        return (
            f"""SELECT Main.id, {lang_colums_select}, {other_colmuns_select}
            FROM {self.table_name} Main {join}
            {where}
            ORDER BY name_en;""",
            params,
        )

    def _get_filter_query(
        self, filter: Filter, lang: str | None = None, only_published: bool = True
    ) -> tuple[str, list[Any]]:
        if filter.id:
            return "WHERE Main.id=%s", [filter.id]

        filter_items = ["published=TRUE"] if only_published else []
        params: list[Any] = []
        if filter.is_group:
            filter_items.append("is_group=TRUE")
        if filter.is_location:
            filter_items.append("is_location=TRUE")
        if filter.is_media:
            filter_items.append("is_media=TRUE")
        if filter.only_with_events:
            if lang:
                filter_items.append(f"Lcached_events.{lang} IS NOT NULL")
            else:
                filter_items.append(
                    "("
                    + " OR ".join(
                        f"Lcached_events.{l} IS NOT NULL" for l in LANGUAGES
                    )
                    + ")"
                )
        if filter.only_with_osm_json:
            filter_items.append("osm_cached_json IS NOT NULL")
        if filter.query:
            languages = [lang] if lang else LANGUAGES
            like_clauses = [
                f"L{name}.{l} ILIKE %s"
                for name in LANG_COLUMNS
                for l in languages
            ]
            filter_items.append(f"({' OR '.join(like_clauses)})")
            params.extend([f"%{filter.query}%"] * len(like_clauses))
        if not filter_items:
            return "", params

        return f"WHERE {' AND '.join(filter_items)}", params

    def _insert_lang_row(
        self, cursor: Any, contact: ContactForOrganize, column: str, languages: str
    ) -> int | None:
        values = [getattr(contact.texts[lang], column) or "" for lang in LANGUAGES]
        if all(
            v == "" for v in values
        ):  # don't insert lang fields if all values are empty
            return None
        placeholders = ", ".join(["%s"] * len(LANGUAGES))
        cursor.execute(
            f"INSERT INTO {self.table_name}_lang({languages}) VALUES ({placeholders}) RETURNING id;",
            values,
        )
        return cursor.fetchone()[0]

    def create(self, contact: ContactForOrganize) -> None:
        languages = ",".join(LANGUAGES)
        with self._connect() as conn, conn.cursor() as cursor:
            # insert language strings into lang table and get the ids
            lang_ids = {
                column: self._insert_lang_row(cursor, contact, column, languages)
                for column in LANG_COLUMNS
            }

            # insert into main table
            columns = [*LANG_COLUMNS, *OTHER_COLUMNS_FULL]
            params: list[Any] = [lang_ids[column] for column in LANG_COLUMNS]
            params.extend(
                [
                    contact.geo_coord,
                    contact.radar_group_id,
                    contact.osm_node_id,
                    bool(contact.is_group),
                    bool(contact.is_location),
                    bool(contact.is_media),
                    contact.email,
                    contact.state,
                    bool(contact.published),
                    None,  # events_cached_at
                    None,  # osm_cached_json
                    None,  # osm_cached_at
                ]
            )
            placeholders = ", ".join(["%s"] * len(columns))
            column_names = ",".join(columns)
            cursor.execute(
                f"INSERT INTO {self.table_name}({column_names}) VALUES ({placeholders});",
                params,
            )

    def update(
        self, id: int, contact: ContactForOrganize, keep_cache: bool = False
    ) -> None:
        lang_columns = ",".join(LANG_COLUMNS)
        languages = ",".join(LANGUAGES)
        with self._connect() as conn, conn.cursor() as cursor:
            cursor.execute(
                f"SELECT {lang_columns} FROM {self.table_name} WHERE id=%s;",
                (id,),
            )
            contact_db_row = cursor.fetchone()
            if contact_db_row is None:
                raise ValueError(f"Contact {id} not found")

            # update language strings in lang table
            for index, column in enumerate(LANG_COLUMNS):
                if keep_cache and column in CACHED_LANG_COLUMNS:
                    continue

                lang_id = contact_db_row[index]
                if not lang_id:
                    lang_id = self._insert_lang_row(
                        cursor, contact, column, languages
                    )
                    if lang_id is not None:
                        cursor.execute(
                            f"UPDATE {self.table_name} SET {column}=%s WHERE id=%s;",
                            (lang_id, id),
                        )
                else:
                    set_clause = ", ".join(
                        [f"{lang}=%s" for lang in LANGUAGES]
                    )
                    values = [
                        getattr(contact.texts[lang], column) or ""
                        for lang in LANGUAGES
                    ]
                    cursor.execute(
                        f"UPDATE {self.table_name}_lang SET {set_clause} WHERE id=%s;",
                        [*values, lang_id],
                    )

            # update main table
            assignments = [
                "geo_coord=%s",
                "radar_group_id=%s",
                "osm_node_id=%s",
                "is_group=%s",
                "is_location=%s",
                "is_media=%s",
                "email=%s",
                "state=%s",
                "published=%s",
            ]
            params: list[Any] = [
                contact.geo_coord,
                contact.radar_group_id,
                contact.osm_node_id,
                bool(contact.is_group),
                bool(contact.is_location),
                bool(contact.is_media),
                contact.email,
                contact.state,
                bool(contact.published),
            ]
            if not keep_cache:
                assignments.extend(
                    [
                        "events_cached_at=%s",
                        "osm_cached_json=%s",
                        "osm_cached_at=%s",
                    ]
                )
                params.extend(
                    [
                        contact.events_cached_at,
                        contact.osm_cached_json,
                        contact.osm_cached_at,
                    ]
                )
            cursor.execute(
                f"UPDATE {self.table_name} SET {', '.join(assignments)} WHERE id=%s;",
                [*params, id],
            )

    def delete(self, id: int) -> None:
        columns = ",".join(LANG_COLUMNS)
        with self._connect() as conn, conn.cursor() as cursor:
            cursor.execute(
                f"SELECT {columns} FROM {self.table_name} WHERE id=%s;",
                (id,),
            )
            lang_ids = [
                value
                for row in cursor.fetchall()
                for value in row
                if value is not None
            ]
            if lang_ids:
                cursor.execute(
                    f"DELETE FROM {self.table_name}_lang WHERE id = ANY(%s);",
                    (lang_ids,),
                )
            cursor.execute(
                f"DELETE FROM {self.table_name} WHERE id=%s;", (id,)
            )

    def contact_to_event_cache(self, count: int) -> list[tuple[int, int]]:
        # returns the contact id and its radar_group_id of count contacts for which the events where never cached or > EVENT_CACHE_VALID_FOR hours ago
        hours_ago = datetime.now() - timedelta(hours=self.EVENT_CACHE_VALID_FOR)
        with self._connect() as conn, conn.cursor() as cursor:
            cursor.execute(
                f"SELECT id, radar_group_id FROM {self.table_name} "
                f"WHERE radar_group_id IS NOT NULL AND (events_cached_at IS NULL OR events_cached_at < %s) "
                f"ORDER BY CASE WHEN events_cached_at IS NULL THEN 0 ELSE 1 END, events_cached_at ASC "
                f"LIMIT {count}",
                (hours_ago,),
            )
            return [(contact_id, radar_group_id) for contact_id, radar_group_id in cursor.fetchall()]

    def update_events_cache(
        self, contact_id: int, events_map: dict[str, str | None]
    ) -> None:
        contact = self.contacts_for_organize(Filter.for_id(contact_id))[0]
        for lang in LANGUAGES:
            contact.texts[lang].cached_events = events_map[lang]
        contact.events_cached_at = datetime.now()
        self.update(contact_id, contact)

    def contact_to_osm_cache(self, count: int) -> list[tuple[int, int]]:
        # returns the contact id and its osm_node_id of count contacts for which the events where never cached or > OSM_CACHE_VALID_FOR hours ago
        hours_ago = datetime.now() - timedelta(hours=self.OSM_CACHE_VALID_FOR)
        with self._connect() as conn, conn.cursor() as cursor:
            cursor.execute(
                f"SELECT id, osm_node_id FROM {self.table_name} "
                f"WHERE osm_node_id IS NOT NULL AND (osm_cached_at IS NULL OR osm_cached_at < %s) "
                f"LIMIT {count}",
                (hours_ago,),
            )
            return [(contact_id, osm_node_id) for contact_id, osm_node_id in cursor.fetchall()]

    def contacts_with_osm(self) -> list[ContactForOrganize]:
        return self.contacts_for_organize(filter=Filter(only_with_osm_json=True))

    def update_osm_json(self, contact_id: int, osm_json: str | None) -> None:
        contact = self.contacts_for_organize(Filter.for_id(contact_id))[0]
        contact.osm_cached_json = osm_json
        contact.osm_cached_at = datetime.now()
        self.update(contact_id, contact)

    def update_osm_info(
        self, contact: ContactForOrganize, osm_info_map: dict[str, str | None]
    ) -> None:
        for lang in LANGUAGES:
            contact.texts[lang].osm_cached_info = osm_info_map[lang]
        self.update(contact.id, contact)
