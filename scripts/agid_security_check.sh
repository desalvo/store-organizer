#!/usr/bin/env sh
set -eu

python -m compileall -q app tests wsgi.py docker-entrypoint.py
python -m pytest -q
python -m bandit -q -r app docker-entrypoint.py wsgi.py
python -m pip_audit -r requirements.txt -r requirements-dev.txt
