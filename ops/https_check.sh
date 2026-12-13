#!/usr/bin/env bash
# Exercise real loopback TLS without modifying the machine trust store.
set -euo pipefail
work=$(mktemp -d)
cleanup(){
  if [[ -n "${worker:-}" ]] && kill -0 "$worker" 2>/dev/null; then
    kill "$worker"
    wait "$worker"
  fi
  if [[ -n "${proxy:-}" ]]; then docker stop "$proxy" >/dev/null; fi
  python -c 'import shutil,sys; shutil.rmtree(sys.argv[1])' "$work"
}
trap cleanup EXIT
export SIS_LOCAL=0 SIS_HOST=localhost
python manage.py check --deploy
gunicorn --no-control-socket --bind 127.0.0.1:9100 --workers 2 sis.wsgi:application &
worker=$!
{
 printf '{\n admin off\n auto_https disable_redirects\n}\n'
 sed '1a\    bind 127.0.0.1' ops/Caddyfile
} > "$work/Caddyfile"
proxy=$(docker create --rm --network host -e SIS_HOST=localhost:9443 caddy:2-alpine)
docker cp "$work/Caddyfile" "$proxy:/etc/caddy/Caddyfile"
docker start "$proxy" >/dev/null
timeout 30 bash -c 'until docker exec "$1" test -f /data/caddy/pki/authorities/local/root.crt; do sleep 1; done' bash "$proxy"
docker exec "$proxy" cat /data/caddy/pki/authorities/local/root.crt > "$work/ca.crt"
check(){
 result=$(curl --noproxy localhost -sS --retry 3 --retry-connrefused --max-time 8 --cacert "$work/ca.crt" -o "$work/response" -w '%{http_code}' -X "$1" "https://localhost:9443/$2")
 echo "$1 /$2 $result"
 [[ "$result" == "$3" ]]
}
check GET healthz 200
check GET readyz 200
check GET assets/app.js 200
check GET api/v1/me 401
check POST api/v1/login 403
kill -0 "$worker"
