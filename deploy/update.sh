#!/usr/bin/env bash
# Pull the latest code and restart the site. Run on the server as the seaapp user:
#   /srv/seaapp/app/deploy/update.sh
set -euo pipefail
cd /srv/seaapp/app
git pull --ff-only
uv sync --frozen --no-dev
uv run --frozen --no-dev python manage.py migrate --noinput
uv run --frozen --no-dev python manage.py collectstatic --noinput
sudo systemctl reload seaapp
echo "Updated to $(git rev-parse --short HEAD)"
