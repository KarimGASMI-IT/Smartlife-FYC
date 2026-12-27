#!/usr/bin/env bash
# Recette de la V0, sans écriture métier ni modification de la configuration.
set -uo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.." || exit 1
echecs=0
total=0

controle() {
    local nom="$1"
    shift
    total=$((total + 1))
    if "$@"; then
        printf 'OK  %s\n' "$nom"
    else
        printf 'ÉCHEC  %s\n' "$nom" >&2
        echecs=$((echecs + 1))
    fi
}

attendre() {
    local fin=$((SECONDS + 75))
    until "$@" >/dev/null 2>&1; do
        if (( SECONDS >= fin )); then
            "$@"
            return $?
        fi
        sleep 3
    done
}

lire() {
    curl --noproxy '*' -fsS --max-time 8 "http://127.0.0.1:$1"
}

environnement() {
    [[ -f .env && ! -L .env && -O .env ]] &&
        [[ $(stat -c '%a' .env) == 600 ]] &&
        git check-ignore -q -- .env &&
        docker compose config -q
}

services() {
    local actifs service manquants=0
    actifs=$(docker compose ps --status running --services) || return 1
    for service in postgres api web minio alloy loki prometheus tempo otel-collector grafana keycloak; do
        if ! grep -Fxq "$service" <<< "$actifs"; then
            echo "Service absent • $service" >&2
            manquants=1
        fi
    done
    return "$manquants"
}

web() {
    lire '80/' | grep -i '<title>SmartLife' >/dev/null &&
        lire '80/api/' | jq -e '.application=="SmartLife" and .environment=="LAB" and .synthetic_data==true' >/dev/null
}

api() {
    lire '8000/health' | jq -e '.status=="ok" and .database=="connected"' >/dev/null &&
        lire '8000/docs' >/dev/null
}

donnees() {
    local resultat
    resultat=$(docker compose exec -T postgres sh -ec '
        export PGPASSWORD="$POSTGRES_PASSWORD"
        exec psql -X -qAt -v ON_ERROR_STOP=1 -h 127.0.0.1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"
    ' <<'SQL'
BEGIN READ ONLY;
SELECT count(*),
       count(*) FILTER (WHERE id BETWEEN 5781 AND 5820
                        AND last_activity_at < now() - INTERVAL '24 months'),
       count(*) FILTER (WHERE anonymized_at IS NOT NULL),
       (SELECT count(*) FROM activity_events WHERE created_at < now() - INTERVAL '13 months')
FROM users;
COMMIT;
SQL
    ) || return 1
    printf '    Utilisateurs | inactifs TP5 | anonymisés | activités anciennes • %s\n' "$resultat"
    [[ "$resultat" =~ ^1000\|40\|0\|[1-9][0-9]*$ ]]
}

minio() {
    lire '9000/minio/health/ready' >/dev/null &&
        docker compose exec -T minio sh -ec 'mc ls "local/$MINIO_BUCKET" >/dev/null'
}

prometheus() {
    lire '9090/-/ready' >/dev/null &&
        lire '9090/api/v1/query?query=up' |
        jq -e '.status=="success" and
            ([.data.result[] | select(.value[1]=="1") | .metric.job] |
             (index("prometheus") != null and index("smartlife-api") != null))' >/dev/null
}

traces() {
    docker compose exec -T api python - < tests/check-trace-pipeline.py
}

controle "Fichier local protégé et Compose valide" environnement
if (( echecs )); then
    echo "Contrôles interrompus avant les appels authentifiés." >&2
    exit 1
fi
controle "Onze services actifs" services
controle "Interface web et proxy Nginx en mode LAB" web
controle "API, documentation et accès PostgreSQL" api
controle "Données de départ et comptes préservés pour le TP5" donnees
controle "MinIO et compartiment des exports" minio
controle "Alloy" attendre lire '12345/-/ready'
controle "Loki" attendre lire '3100/ready'
controle "Prometheus et ses deux cibles" attendre prometheus
controle "Chaîne OTLP, Collector et Tempo" traces
controle "Grafana, tableaux, métriques, journal et trace HTTP/SQL" python3 tests/check-grafana.py
controle "Keycloak, console et découverte OIDC" python3 tests/check-keycloak.py
controle "Plan du générateur de trafic" python3 scripts/generate-traffic.py --users 200 --dry-run

printf '\n%d contrôles • %d échec(s)\n' "$total" "$echecs"
if (( echecs )); then
    echo "RECETTE SMARTLIFE V0 : ÉCHEC" >&2
    exit 1
fi
echo "RECETTE SMARTLIFE V0 : OK"
