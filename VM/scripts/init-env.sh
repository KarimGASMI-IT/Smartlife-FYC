#!/usr/bin/env bash
# SmartLife-FYC — Initialisation de l'environnement local.

set -euo pipefail

cd "$(dirname "${BASH_SOURCE[0]}")/.."

umask 077

if [ -f .env ]; then
    chmod 600 .env

    if grep -q '^MINIO_ROOT_USER=' .env &&
       grep -q '^MINIO_ROOT_PASSWORD=.\+' .env &&
       grep -q '^MINIO_BUCKET=' .env; then

        echo "Configuration existante conservée."
        exit 0
    fi

    if grep -q '^MINIO_' .env; then
        echo "Configuration MinIO partielle : vérification nécessaire."
        exit 1
    fi

    MINIO_PASSWORD=$(openssl rand -hex 24)

    {
        printf '\n# MinIO — Stockage objet\n'
        printf 'MINIO_ROOT_USER=smartlife-admin\n'
        printf 'MINIO_ROOT_PASSWORD=%s\n' "$MINIO_PASSWORD"
        printf 'MINIO_BUCKET=exports\n'
    } >> .env

    echo "Configuration MinIO ajoutée."
    echo "Identifiants PostgreSQL conservés."

else
    POSTGRES_PASSWORD=$(openssl rand -hex 24)
    MINIO_PASSWORD=$(openssl rand -hex 24)

    (
        set -o noclobber

        sed \
            -e "s/^POSTGRES_PASSWORD=.*/POSTGRES_PASSWORD=${POSTGRES_PASSWORD}/" \
            -e "s/^MINIO_ROOT_PASSWORD=.*/MINIO_ROOT_PASSWORD=${MINIO_PASSWORD}/" \
            .env.example > .env
    )

    echo "Configuration locale créée."
fi

echo "Les secrets restent dans le fichier .env."
