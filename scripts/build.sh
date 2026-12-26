#!/usr/bin/env bash
# Build step on Render.
set -o errexit

pip install -r requirements.txt
python manage.py collectstatic --no-input
python manage.py migrate --no-input
python manage.py createcachetable
python manage.py ensure_admin
# Without DEMO_PASSWORD the command would print a random password in the build log.
if [ -n "${DEMO_PASSWORD:-}" ]; then
  python manage.py seed_demo --if-empty
fi
python manage.py check --deploy
