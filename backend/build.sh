#!/usr/bin/env bash
# Build script for Render. Database must be an external PostgreSQL service
# such as Neon because Render's free Postgres expires after 30 days.
set -o errexit

pip install --upgrade pip
pip install -r requirements.txt
python manage.py collectstatic --no-input
python manage.py migrate --no-input
if [ -n "${ADMIN_EMAIL:-}" ] && [ -n "${ADMIN_PASSWORD:-}" ]; then
  python manage.py create_admin_from_env
fi
