#!/bin/sh
# Start-up script for the container: prepare the database, then run the
# web server.
set -e

# The database server may still be starting, so retry the migrations a
# few times before giving up.
attempt=1
max_attempts=20
until python manage.py migrate --noinput; do
    if [ "$attempt" -ge "$max_attempts" ]; then
        echo "The database is still unavailable; giving up." >&2
        exit 1
    fi
    echo "Database not ready (attempt $attempt of $max_attempts); retrying..."
    attempt=$((attempt + 1))
    sleep 3
done

# Optionally load the demo accounts and articles (safe to repeat).
if [ "$LOAD_DEMO_DATA" = "True" ] || [ "$LOAD_DEMO_DATA" = "true" ]; then
    python manage.py seed_demo
fi

# Listen on all interfaces so the site is reachable from outside the
# container.
exec python manage.py runserver 0.0.0.0:8000
