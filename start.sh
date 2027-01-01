#!/bin/sh
# Mac and Linux
cd "$(dirname "$0")" || exit 1
[ -f .venv/installed.txt ] || { python3 -m venv .venv && .venv/bin/pip install -q -r requirements.txt && echo ok > .venv/installed.txt; } || exit 1
exec .venv/bin/python app/server.py
