#!/usr/bin/env bash
# SmartLife-FYC — Initialisation du stockage objet.

set -euo pipefail

cd "$(dirname "${BASH_SOURCE[0]}")/.."

docker compose exec -T minio sh -ec '
    mc alias set local \
        http://127.0.0.1:9000 \
        "$MINIO_ROOT_USER" \
        "$MINIO_ROOT_PASSWORD" > /dev/null

    mc mb --ignore-existing "local/$MINIO_BUCKET"

    mc ls local
'

echo "Initialisation du stockage objet terminée."
