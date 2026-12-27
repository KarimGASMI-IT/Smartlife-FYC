#!/usr/bin/env bash
# Tester le premier démarrage hors du dépôt réel, sans appeler Docker.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
umask 077
racine=$(mktemp -d)
trap 'rm -rf -- "$racine"' EXIT
mkdir -p "$racine/VM/scripts"
cp .env.example "$racine/VM/"
cp scripts/init-env.sh scripts/init-grafana.py scripts/init-keycloak.py "$racine/VM/scripts/"
cd "$racine"
git init -q
printf '.env\n' > .gitignore
cd VM

bash scripts/init-env.sh >/dev/null
git check-ignore -q -- .env
[[ $(stat -c '%a' .env) == 600 ]]
python3 - <<'PY'
from pathlib import Path
import re

values = []
for key in ("POSTGRES_PASSWORD", "MINIO_ROOT_PASSWORD",
            "GRAFANA_ADMIN_PASSWORD", "KEYCLOAK_ADMIN_PASSWORD"):
    found = re.findall("^" + key + "=([0-9a-f]{48})$", Path(".env").read_text(), re.M)
    if len(found) != 1:
        raise SystemExit("Initialisation incorrecte de " + key)
    values.extend(found)
if len(set(values)) != 4:
    raise SystemExit("Secrets en double.")
PY
cp .env premier.env
bash scripts/init-env.sh >/dev/null
cmp -s .env premier.env
echo "OK  Quatre secrets distincts, mode 600 et seconde exécution identique"

sed '/^GRAFANA_ADMIN_PASSWORD=/d; /^KEYCLOAK_ADMIN_PASSWORD=/d' premier.env > .env
bash scripts/init-env.sh >/dev/null
sed '/^GRAFANA_ADMIN_PASSWORD=/d; /^KEYCLOAK_ADMIN_PASSWORD=/d' premier.env > attendu
sed '/^GRAFANA_ADMIN_PASSWORD=/d; /^KEYCLOAK_ADMIN_PASSWORD=/d' .env | cmp -s - attendu
grep -q '^GRAFANA_ADMIN_PASSWORD=.' .env
grep -q '^KEYCLOAK_ADMIN_PASSWORD=.' .env
echo "OK  Migration sans modification des variables de base"

sed '/^MINIO_ROOT_PASSWORD=/d' premier.env > .env
cp .env incomplet
if bash scripts/init-env.sh >/dev/null 2>&1; then
    echo "ÉCHEC  Configuration MinIO incomplète acceptée" >&2
    exit 1
fi
cmp -s .env incomplet
echo "OK  Configuration MinIO partielle refusée et conservée"
