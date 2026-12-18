#!/usr/bin/python3

import os
import sys
import logging
from logging.handlers import RotatingFileHandler

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(BASE, "packages"))
os.environ["PSYCOPG_IMPL"] = "binary"

LOG_FILE = os.path.join(BASE, "debug.log")

handler = RotatingFileHandler(
    LOG_FILE,
    maxBytes=2_000_000,
    backupCount=3,
)
handler.setLevel(logging.INFO)
handler.setFormatter(logging.Formatter(
    "%(asctime)s [%(levelname)s] %(name)s: %(message)s"
))

root = logging.getLogger()
root.setLevel(logging.DEBUG)
root.addHandler(handler)

try:
    from app import app
except Exception:
    logging.getLogger("run.cgi").exception("import failed")
    sys.stdout.write("Content-Type: text/plain\n\nImport failed - see debug.log\n")
    sys.exit(0)

from wsgiref.handlers import CGIHandler

class ScriptNameStripper(object):
  def __init__(self, app):
    self.app = app

  def __call__(self, environ, start_response):
    environ['SCRIPT_NAME'] = ''
    return self.app(environ, start_response)

try:
    app = ScriptNameStripper(app)
    CGIHandler().run(app)
except Exception:
    logging.getLogger("run.cgi").exception("request failed")
    raise
