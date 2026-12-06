#!/usr/bin/env bash
# SmartLife-FYC - Initialisation de l'environnement local

set -euo pipefail

cd "$(dirname "${BASH_SOURCE[0]}")/.."

if [ -e .env ]; then
    echo ".env existe deja : aucune modification."
    exit 0
fi

umask 077

POSTGRES_PASSWORD=$(openssl rand -hex 24)

(
    set -o noclobber
    sed "s/^POSTGRES_PASSWORD=.*/POSTGRES_PASSWORD=${POSTGRES_PASSWORD}/" \
        .env.example > .env
)

echo "Configuration .env generee."
echo "Les secrets restent dans le fichier local."
