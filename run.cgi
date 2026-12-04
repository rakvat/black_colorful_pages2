#!/usr/bin/python3

# for debug
# print("Content-Type: text/plain")
# print()

import sys
sys.path.insert(0, "/usr/www/users/evm5qy/cgi-test/packages")
from wsgiref.handlers import CGIHandler
from app import app

CGIHandler().run(app)

# try:
# except Exception as e:
#     # for debug, remove later
#     print("exception", e)
