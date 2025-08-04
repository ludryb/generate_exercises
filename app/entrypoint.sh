#!/bin/bash
echo "Waiting for DB to be ready..."

until pg_isready -h "$POSTGRES_HOST" -p "$POSTGRES_PORT" -U "$POSTGRES_USER"; do
  >&2 echo " Waiting for PostgreSQL at $POSTGRES_HOST:$POSTGRES_PORT..."
  sleep 1
done

echo "DB is ready. Initializing (if needed)..."
python -c "from database.database import init_db; init_db()"

echo "Starting application..."
exec uvicorn api:app --host 0.0.0.0 --port 8080