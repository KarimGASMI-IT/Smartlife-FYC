#!/usr/bin/env bash
# Initialiser les secrets des quatre services sans remplacer les valeurs existantes.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
umask 077

refuser() { printf 'Arrêt • %s\n' "$1" >&2; exit 1; }

[[ ! -L .env ]] || refuser "Lien symbolique .env refusé."
git check-ignore -q -- .env || refuser "Le fichier .env doit être ignoré par Git."
[[ -f .env.example ]] || refuser "Modèle .env.example introuvable."

# Une seule initialisation à la fois, sans créer de fichier de verrou.
exec 9< .env.example
flock -x 9

if [[ ! -e .env ]]; then
    # Ne jamais laisser un fichier incomplet si la génération échoue.
    python3 - <<'PY'
import os
from pathlib import Path
import re
import secrets
import tempfile

data = Path(".env.example").read_text(encoding="utf-8")
for key in ("POSTGRES_PASSWORD", "MINIO_ROOT_PASSWORD"):
    data, count = re.subn(r"^" + key + r"=.*$", key + "=" + secrets.token_hex(24),
                          data, flags=re.MULTILINE)
    if count != 1:
        raise SystemExit("Vérifier la ligne du modèle pour " + key)
with tempfile.NamedTemporaryFile("w", dir=".", encoding="utf-8") as temp:
    temp.write(data.rstrip("\n") + "\n")
    temp.flush()
    os.fsync(temp.fileno())
    os.link(temp.name, ".env")
PY
    echo "Configuration de base créée."
fi

[[ -f .env && -O .env ]] || refuser "Fichier .env local attendu."
chmod 600 .env

verifier_variable() {
    local cle="$1"
    [[ $(grep -cE "^${cle}=" .env) -eq 1 ]] &&
        grep -qE "^${cle}=[^[:space:]]" .env ||
        refuser "Variable absente, vide ou dupliquée dans .env • $cle"
}

for cle in COMPOSE_PROJECT_NAME POSTGRES_DB POSTGRES_USER POSTGRES_PASSWORD; do
    verifier_variable "$cle"
done

# Migration des premiers environnements, antérieurs au stockage objet.
if ! grep -qE '^[[:space:]]*(export[[:space:]]+)?MINIO_' .env; then
    python3 - <<'PY'
from pathlib import Path
import secrets

with Path(".env").open("a", encoding="utf-8") as env:
    env.write("\nMINIO_ROOT_USER=smartlife-admin\nMINIO_ROOT_PASSWORD=" +
              secrets.token_hex(24) + "\nMINIO_BUCKET=exports\n")
PY
fi

for cle in MINIO_ROOT_USER MINIO_ROOT_PASSWORD MINIO_BUCKET; do
    verifier_variable "$cle"
done

python3 scripts/init-grafana.py
python3 scripts/init-keycloak.py
echo "ENVIRONNEMENT SMARTLIFE V0 : OK"
