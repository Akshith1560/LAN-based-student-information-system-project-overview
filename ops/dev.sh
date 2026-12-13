#!/usr/bin/env bash
set -euo pipefail
if [[ ! -e .env ]]; then
  umask 077
  set -C
  # Isolate new checkouts from other local databases and persistent volumes.
  DB_CONTAINER="sis-dev-$(openssl rand -hex 8)"
  PGPASSWORD=$(openssl rand -hex 32)
  SIS_SECRET=$(openssl rand -hex 40)
  docker run -d --name "$DB_CONTAINER" --restart unless-stopped \
    -e POSTGRES_PASSWORD="$PGPASSWORD" -e POSTGRES_DB=sis \
    -p 127.0.0.1::5432 -v "$DB_CONTAINER-data:/var/lib/postgresql/data" postgres:16
  PGPORT=$(docker port "$DB_CONTAINER" 5432/tcp | cut -d: -f2)
  [[ "$PGPORT" =~ ^[0-9]+$ ]]
  {
    echo "export PGHOST=127.0.0.1 PGPORT=$PGPORT PGUSER=postgres PGDATABASE=sis SIS_LOCAL=1"
    echo "export DB_CONTAINER=$DB_CONTAINER"
    echo "export SIS_SECRET=$SIS_SECRET"
    echo "export PGPASSWORD=$PGPASSWORD"
  } > .env
fi
source .env
export DB_CONTAINER=${DB_CONTAINER:-sis-postgres}
export PGDATABASE=sis
[[ "$PGHOST" = 127.0.0.1 && "$PGPORT" =~ ^[0-9]+$ && "$SIS_LOCAL" = 1 ]]
docker start "$DB_CONTAINER"
[[ "$(docker port "$DB_CONTAINER" 5432/tcp)" = "127.0.0.1:$PGPORT" ]]
timeout 60 bash -c 'until docker exec "$DB_CONTAINER" pg_isready -q -h 127.0.0.1 -U postgres -d sis; do sleep 1; done'
uv sync --frozen
npm ci
npx tsc
source .venv/bin/activate
python manage.py migrate
python manage.py collectstatic --noinput
python manage.py check
