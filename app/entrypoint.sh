#!/bin/bash
# echo "Waiting for DB to be ready..."

# until pg_isready -h "$POSTGRES_HOST" -p "$POSTGRES_PORT" -U "$POSTGRES_USER"; do
#   >&2 echo " Waiting for PostgreSQL at $POSTGRES_HOST:$POSTGRES_PORT..."
#   sleep 1
# done

# echo "DB is ready. Initializing (if needed)..."
# python -c "from database.database import init_db; init_db()"

# echo "Starting application..."
# exec uvicorn api:app --host 0.0.0.0 --port 8080

#!/usr/bin/env bash
set -e

echo "Waiting for DB to be ready..."
echo "ENV check:"
echo "POSTGRES_HOST=${POSTGRES_HOST}"
echo "POSTGRES_PORT=${POSTGRES_PORT}"
echo "POSTGRES_DB=${POSTGRES_DB}"
echo "POSTGRES_USER=${POSTGRES_USER}"
# until pg_isready -h "${POSTGRES_HOST:-gen_ex_postgres}" -p "${POSTGRES_PORT:-5432}" -U "${POSTGRES_USER:-admin}"; do
until pg_isready -h "$POSTGRES_HOST" -p "$POSTGRES_PORT" -U "$POSTGRES_USER"; do
  >&2 echo "  ▸ PostgreSQL is unavailable – sleeping"
  sleep 1
done

if [ "${SKIP_INIT_DB:-0}" != "1" ]; then
  echo "DB is ready. Initialising (if needed) ..."
  python - <<'PY'
import os
from database.database import init_db

run_smoke = os.getenv("RUN_SMOKE", "1").lower() not in ("0", "false")
init_db(run_smoke=run_smoke)
PY
else
  echo "DB init skipped (SKIP_INIT_DB=1)"
fi

echo "Starting application..."
if [ "$#" -eq 0 ]; then
  exec uvicorn api:app --host 0.0.0.0 --port 8080 --reload
else
  exec "$@"
fi

if [ "$SKIP_INIT_DB" != "1" ]; then init_db; fi
# Не забыть запускать вот эту херню, чтобы ямл скопировал поведение с хоста 
# и не пришлось отключать монтирование наружу для апа
# chmod +x ./app/entrypoint.sh
