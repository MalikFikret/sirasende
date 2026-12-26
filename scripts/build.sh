#!/usr/bin/env bash
# Build step on Render.
set -o errexit

pip install -r requirements.txt
python manage.py collectstatic --no-input
python manage.py migrate --no-input
python manage.py createcachetable
python manage.py ensure_admin
python manage.py check --deploy
