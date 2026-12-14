#!/usr/bin/env bash
set -euo pipefail
python -m pip install -r requirements.txt
python manage.py collectstatic --noinput
python manage.py migrate --noinput
if [ -n "${DEMO_PASSWORD:-}" ]; then
    python manage.py setup_demo
fi