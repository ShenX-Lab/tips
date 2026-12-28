#!/bin/sh
set -eu
if [ "$#" -gt 0 ]; then exec "$@"; fi
python manage.py init_sqlite
python manage.py migrate --noinput
exec supervisord -c /etc/supervisor/supervisord.conf -n
