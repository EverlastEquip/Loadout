#!/bin/sh
# Container entrypoint: migrate -> collectstatic -> gunicorn (spec §9, MS10).
# Migrations run before the server boots so the schema is always current.
set -e

echo "Running migrations…"
python manage.py migrate --noinput

echo "Collecting static files (incl. the SPA bundle)…"
python manage.py collectstatic --noinput

echo "Starting gunicorn…"
exec gunicorn loadout.wsgi:application \
    --bind 0.0.0.0:8000 \
    --workers "${GUNICORN_WORKERS:-3}" \
    --access-logfile - \
    --error-logfile -
