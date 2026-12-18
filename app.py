import os
from datetime import datetime, timedelta
from functools import wraps

import bcrypt
from flask import (
    Flask,
    Response,
    abort,
    make_response,
    redirect,
    render_template,
    request,
    url_for,
)
from constants import LANGUAGES
from l10n.l import L
from model import ContactForOrganize, Filter
from osm import get_raw_osm_json, parse_osm_json
from persistence import DBContact
from radar import Radar
from dotenv import load_dotenv

NUM_RADAR_IDS_TO_CACHE_PER_REQUEST = 8
NUM_OSM_IDS_TO_CACHE_PER_REQUEST = 10

load_dotenv()

def create_app():
    app = Flask(__name__)
    app.config.from_prefixed_env()
    app.config.setdefault("SEND_FILE_MAX_AGE_DEFAULT", 60 * 60 * 24 * 30)
    return app

app = create_app()

def _db_conninfo() -> dict[str, str | int]:
    # A conninfo dict is used instead of a URL so that passwords containing
    # URL-special characters don't need percent-encoding.
    keys = [
        "POSTGRES_HOST",
        "POSTGRES_PORT",
        "POSTGRES_USER",
        "POSTGRES_PASSWORD",
        "POSTGRES_DB",
    ]
    missing = [key for key in keys if not os.environ.get(key)]
    if missing:
        raise ValueError(f"Missing environment variables: {', '.join(missing)}")
    return {
        "host": os.environ["POSTGRES_HOST"],
        "port": int(os.environ["POSTGRES_PORT"]),
        "user": os.environ["POSTGRES_USER"],
        "password": os.environ["POSTGRES_PASSWORD"],
        "dbname": os.environ["POSTGRES_DB"],
    }


def db_contact() -> DBContact:
    return DBContact(_db_conninfo(), app.config["TABLE_NAME"])


def auth_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        auth = request.authorization
        if auth and auth.username == app.config["ORGANIZE_LOGIN"]:
            hashed = app.config["ORGANIZE_PASSWORD"].encode("utf-8")
            entered = auth.password.encode("utf-8")
            if bcrypt.checkpw(entered, hashed):
                return f(*args, **kwargs)

        return Response(
            "Could not verify your access level for that URL.\n"
            "You have to login with proper credentials",
            401,
            {"WWW-Authenticate": "Basic realm='Login Required'"},
        )

    return decorated


def _contact_from_form() -> ContactForOrganize:
    try:
        return ContactForOrganize.from_form_data(request.form)
    except ValueError:
        abort(400)


def _get_lang():
    lang_pararameter = request.args.get("lang") or app.config["DEFAULT_LANG"]
    return (
        lang_pararameter
        if lang_pararameter in LANGUAGES
        else app.config["DEFAULT_LANG"]
    )


@app.route("/")
def index():
    lang = _get_lang()
    return render_template(f"index_{lang}.html", lang=lang, L=L[lang])


@app.route("/list")
def list():
    filter = Filter.from_request(request)
    lang = _get_lang()
    contacts = db_contact().contacts(filter=filter, lang=lang)

    return render_template("list.html", contacts=contacts, lang=lang, L=L[lang])


@app.route("/list/<int:id>")
def list_entry(id):
    filter = Filter.for_id(id)
    lang = _get_lang()
    contacts = db_contact().contacts(filter=filter, lang=lang)

    return render_template("list.html", contacts=contacts, lang=lang, L=L[lang])


@app.route("/print_list")
def print_list():
    lang = _get_lang()
    contacts = db_contact().contacts(filter=Filter(), lang=lang)

    return render_template("print_list.html", contacts=contacts, lang=lang, L=L[lang])


@app.route("/print_event_list")
def print_event_list():
    lang = _get_lang()
    contacts = db_contact().contacts(
        filter=Filter(only_with_events=True), lang=lang
    )

    return render_template(
        "print_event_list.html", contacts=contacts, lang=lang, L=L[lang]
    )


@app.route("/imprint")
def imprint():
    lang = _get_lang()
    return render_template("imprint.html", lang=lang, L=L[lang])


@app.route("/organize", methods=["GET", "POST"])
@auth_required
def organize():
    if request.method == "POST":
        db_contact().create(_contact_from_form())

    filter = Filter.from_request(request)
    contacts = db_contact().contacts_for_organize(filter=filter)
    return render_template(
        "organize.html", contacts=contacts, languages=LANGUAGES, L=L["en"]
    )


@app.route("/organize/new", methods=["GET"])
@auth_required
def organize_new():
    contact = ContactForOrganize.empty()
    return render_template(
        "organize_new.html", contact=contact, languages=LANGUAGES, L=L["en"]
    )


@app.route("/organize/<int:id>/edit", methods=["GET"])
@auth_required
def organize_edit(id: int):
    filter = Filter.for_id(id)
    contacts = db_contact().contacts_for_organize(filter=filter)
    if not contacts:
        abort(404)
    return render_template(
        "organize_edit.html", contact=contacts[0], languages=LANGUAGES, L=L["en"]
    )


@app.route("/organize/<int:id>", methods=["DELETE", "POST"])
@auth_required
def organize_contact(id: int):
    if (
        request.method == "POST"
    ):  # REST PUT semantics, but restricted to form method options
        try:
            db_contact().update(id, _contact_from_form(), keep_cache=True)
        except ValueError:
            abort(404)
    return redirect(url_for("organize"))


@app.route("/organize/<int:id>/delete", methods=["POST"])
@auth_required
def organize_contact_delete(id: int):
    if (
        request.method == "POST"
    ):  # REST DELETE semantics, but restricted to form method options
        db_contact().delete(id)
    return redirect(url_for("organize"))


@app.route("/update-events", methods=["GET"])
def update_events():
    lang = _get_lang()
    try:
        id = int(request.args.get("id", "0"))
    except ValueError:
        abort(400)
    contacts = db_contact().contacts_for_organize(filter=Filter.for_id(id))
    if len(contacts) == 0 or contacts[0].radar_group_id is None:
        abort(404)
    one_hour_ago = datetime.now() - timedelta(hours=1)
    if contacts[0].events_cached_at and contacts[0].events_cached_at > one_hour_ago:
        return {"status": 304}  # not modified
    try:
        events_map = Radar(contacts[0].radar_group_id).get_events()
    except Exception:
        return {"events": contacts[0].texts[lang].cached_events, "status": 200}
    db_contact().update_events_cache(id, events_map)
    return {"events": events_map[lang], "status": 200}


@app.route("/cache-events", methods=["GET"])
def cache_events():
    contact_and_radar_ids = db_contact().contact_to_event_cache(
        count=NUM_RADAR_IDS_TO_CACHE_PER_REQUEST
    )
    if not len(contact_and_radar_ids):
        return "nothing to cache"

    failed_ids = []
    for contact_id, radar_group_id in contact_and_radar_ids:
        try:
            events_map = Radar(radar_group_id).get_events()
            db_contact().update_events_cache(contact_id, events_map)
        except Exception:
            failed_ids.append(contact_id)
    return f"cached: {[contact_id for (contact_id, _) in contact_and_radar_ids]}. failed: {failed_ids}."


@app.route("/cache-osm-data", methods=["GET"])
def cache_osm_data():
    contact_and_osm_node_ids = db_contact().contact_to_osm_cache(
        count=NUM_OSM_IDS_TO_CACHE_PER_REQUEST
    )
    if not len(contact_and_osm_node_ids):
        return "nothing to cache"
    for contact_id, osm_node_id in contact_and_osm_node_ids:
        osm_json = get_raw_osm_json(osm_node_id)
        db_contact().update_osm_json(contact_id, osm_json)
    return f"cached {[contact_id for (contact_id, _) in contact_and_osm_node_ids]}"


@app.route("/parse-osm-data", methods=["GET"])
def parse_osm_data():
    contacts_with_osm = db_contact().contacts_with_osm()
    failed = []
    for contact in contacts_with_osm:
        try:
            osm_info_map = parse_osm_json(contact.osm_cached_json)
            db_contact().update_osm_info(contact, osm_info_map)
        except Exception:
            failed.append(contact.id)

    return f"parsed {len(contacts_with_osm)} contacts with OSM. Failed: {failed}"


@app.route("/favicon.ico")
def favicon():
    return redirect(url_for("static", filename="favicon.ico"))


@app.route("/sitemap.xml")
def sitemap():
    template = render_template("sitemap.xml", today=datetime.now().date().isoformat())
    response = make_response(template)
    response.headers["Content-Type"] = "application/xml"
    return response
