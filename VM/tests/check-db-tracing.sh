#!/usr/bin/env bash
# Recette isolée du traçage, sans accès à la base SmartLife ni au fichier .env.
set -euo pipefail
cd "$(dirname "$0")/.."

api_image=smartlife-api:otel-test
pg_image=postgres:16-bookworm@sha256:cd0e9518bda5f2ea667ff84d22795d089720c883f288e215d97ce57437e8ef37

echo "========== CONSTRUCTION DE L'IMAGE DE TEST =========="
docker build -t "$api_image" ./api

echo "========== TEST HTTP HORS RÉSEAU =========="
docker run --rm --network none -i "$api_image" python - < tests/test_http_tracing.py

echo "========== POSTGRESQL TEMPORAIRE =========="
POSTGRES_PASSWORD=$(python3 -c 'import secrets; print(secrets.token_hex(24))')
export POSTGRES_PASSWORD
export POSTGRES_DB=smartlife_trace_test POSTGRES_USER=trace_test
export POSTGRES_HOST=127.0.0.1 POSTGRES_PORT=5432

pg_id=$(docker run --rm -d --network none \
    --tmpfs /var/lib/postgresql/data:rw,size=256m \
    -e POSTGRES_DB -e POSTGRES_USER -e POSTGRES_PASSWORD \
    "$pg_image" -c listen_addresses=127.0.0.1)

cleanup() {
    docker stop --time 10 "$pg_id" >/dev/null || true
}
trap cleanup EXIT

ready=0
for attempt in {1..60}; do
    if docker exec "$pg_id" pg_isready -q -h 127.0.0.1 \
        -U "$POSTGRES_USER" -d "$POSTGRES_DB"; then
        ready=1
        break
    fi
    sleep 1
done
if [[ "$ready" != 1 ]]; then
    echo "La base de test ne répond pas." >&2
    exit 1
fi

docker exec "$pg_id" postgres --version
echo "========== TEST DES TRACES POSTGRESQL =========="
docker run --rm --network "container:$pg_id" \
    --mount "type=bind,source=$PWD/tests,target=/tests,readonly" \
    -e PYTHONPATH=/app:/tests \
    -e POSTGRES_HOST -e POSTGRES_PORT -e POSTGRES_DB \
    -e POSTGRES_USER -e POSTGRES_PASSWORD \
    "$api_image" python -B /tests/test_db_tracing.py
