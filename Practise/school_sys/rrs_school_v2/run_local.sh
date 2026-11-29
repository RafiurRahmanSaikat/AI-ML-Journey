#!/usr/bin/env bash
# Usage: ./run_local.sh            -> empty school (only name + logo + NCTB setup), admin / password123
#        ./run_local.sh --seed     -> also load full test data
set -euo pipefail
cd "$(dirname "$0")"
[ -d .venv ] || python3 -m venv .venv
. .venv/bin/activate
pip install -q -r requirements.txt
python manage.py migrate
[ "${1:-}" = "--seed" ] && python manage.py seed_data --reset
python manage.py runserver 0.0.0.0:8000
