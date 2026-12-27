#!/usr/bin/env bash
# Démarrage de la V0 sur une VM de laboratoire.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
for outil in git python3 docker flock curl jq; do
    command -v "$outil" >/dev/null || { echo "Outil requis • $outil" >&2; exit 1; }
done
docker compose version
docker info >/dev/null
if [[ ! -e .env ]]; then
    projet=$(sed -n 's/^COMPOSE_PROJECT_NAME=//p' .env.example)
    [[ -n "$projet" ]] || { echo "Nom du projet absent du modèle" >&2; exit 1; }
    existants=$(docker volume ls -q --filter "label=com.docker.compose.project=$projet")
    if [[ -n "$existants" ]]; then
        echo "Volumes existants sans .env. Restaurer le fichier d'origine avant de relancer." >&2
        exit 1
    fi
fi
./scripts/init-env.sh
docker compose config -q
docker compose up -d --build --wait --wait-timeout 300
./scripts/init-minio.sh
# Nginx doit résoudre la nouvelle adresse de l'API après une reconstruction.
docker compose exec -T web nginx -t
docker compose exec -T web nginx -s reload
exec ./scripts/check-base.sh
