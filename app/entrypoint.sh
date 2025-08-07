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
until pg_isready -h "${POSTGRES_HOST:-database_pg}" -p "${POSTGRES_PORT:-5432}" -U "${POSTGRES_USER:-postgres}"; do
  >&2 echo "  ▸ PostgreSQL is unavailable – sleeping"
  sleep 1
done

echo "DB is ready. Initialising (if needed) ..."
python - <<'PY'
from database.database import init_db
init_db()
PY

echo "Starting application..."
if [ "$#" -eq 0 ]; then
  exec uvicorn api:app --host 0.0.0.0 --port 8080
else
  exec "$@"
fi


# Не забыть запускать вот эту херню, чтобы ямл скопировал поведение с хоста 
# и не пришлось отключать монтирование наружу для апа
# chmod +x ./app/entrypoint.sh
