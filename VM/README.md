# SmartLife-FYC — Laboratoire V0

Projet FYC du mastère Sécurité des réseaux et du cloud. Le laboratoire accompagne
le parcours « Observabilité, sécurité et minimisation des données : concevoir
sans surcollecter ». L'application simule un espace de suivi du bien-être et
l'export de données personnelles fictives.

> **Laboratoire pédagogique isolé.** La V0 contient des défauts intentionnels
> qui servent de point de départ aux TP. Utiliser uniquement des données
> synthétiques et conserver les interfaces sur la boucle locale. Ne pas
> déployer cette configuration en production ni l'exposer à Internet.

## Prérequis

- Ubuntu 24.04 LTS sur une VM x86-64 isolée, avec 4 vCPU.
- 12 à 16 Gio de RAM et environ 100 Gio de disque conseillés.
  Le LAB de référence a été développé sur une VM de 12 Go de RAM et 100 Go de disque.
- Docker Engine, le module Docker Compose, Git, Bash, Python 3, curl, jq et flock.
- Accès réseau pour le téléchargement des images et la compilation de MinIO.
- Accès SSH depuis le poste de travail et autorisation d'utiliser Docker dans la VM.

## Architecture

```mermaid
flowchart TD
    W["Navigateur / SSH"] --> N["Nginx • Web"]
    N --> A["FastAPI"]
    A --> P["PostgreSQL"]
    A --> M["MinIO • exports JSON"]
    A --> F["Fichier de journaux"]
    F --> AL["Grafana Alloy"]
    AL --> L["Loki"]
    A --> O["OpenTelemetry Collector"]
    O --> T["Tempo"]
    PR["Prometheus"] -->|Collecte /metrics| A
    G["Grafana"] --> PR
    G --> L
    G --> T
    W --> G
    W --> K["Keycloak • TP7"]
```

Grafana interroge Prometheus, Loki et Tempo sur le réseau Docker. Keycloak
est disponible pour le TP7. Son intégration OIDC avec Grafana fait partie
des exercices, tandis que la V0 utilise l'accès local de Grafana.

## Démarrage

Cloner le dépôt dans la VM, puis exécuter les commandes depuis sa racine.

```bash
cd VM
./scripts/start-lab.sh
```

Le script prépare le fichier local `.env`, génère les secrets manquants,
construit les images locales, démarre Compose, initialise le bucket MinIO et
exécute les contrôles de disponibilité et d'intégration. Le premier lancement
peut durer plusieurs minutes, selon le cache et le réseau.

Résultat attendu :

```text
13 contrôles • 0 échec(s)
RECETTE SMARTLIFE V0 : OK
```

Les secrets générés restent dans `VM/.env` (permissions 600). Conserver le
fichier associé aux volumes. Le modèle `.env.example` est versionné sans
mot de passe réel. L'installation de Grafana et de Keycloak est reproductible
sans importer de secret depuis le dépôt.

## Accès depuis le poste de travail

Créer les redirections SSH locales suivantes vers le serveur SSH de la VM.
Ces cinq tunnels suffisent pour la V0.

| Interface | Port local du poste | Destination dans la VM | URL de consultation |
|---|---:|---|---|
| Application Web | 18080 | 127.0.0.1:80 | http://127.0.0.1:18080 |
| API FastAPI | 18000 | 127.0.0.1:8000 | http://127.0.0.1:18000/docs |
| Console MinIO | 19001 | 127.0.0.1:9001 | http://127.0.0.1:19001 |
| Grafana | 13000 | 127.0.0.1:3000 | http://127.0.0.1:13000 |
| Keycloak | 18081 | 127.0.0.1:8080 | http://127.0.0.1:18081/admin/master/console/ |

Les autres services techniques restent consultables depuis la VM et à travers
les interfaces qui les utilisent. Le port public du poste pour Keycloak doit
rester 18081 afin de correspondre à l'adresse OIDC configurée.

Utiliser les identifiants locaux définis dans `.env` pour MinIO et le compte
initial `admin` pour Grafana et Keycloak. Voir les guides
[Grafana](config/grafana/README.md) et [Keycloak](config/keycloak/README.md).
Ne jamais copier les secrets dans un rendu ou une capture.

Deux tableaux sont provisionnés dans Grafana :

- [SmartLife • Vue d'ensemble](http://127.0.0.1:13000/d/smartlife-v0)
- [SmartLife • Cardinalité des métriques](http://127.0.0.1:13000/d/smartlife-cardinalite)

## Données et exercices

La base PostgreSQL initialise 1 000 utilisateurs fictifs et des activités
synthétiques, dont 40 comptes inactifs et 6 800 activités anciennes pour le TP
sur la rétention. Les dates initiales sont relatives au premier démarrage.

| Thème | État de départ volontaire de la V0 |
|---|---|
| Journaux | Des adresses e-mail, IP et jetons fictifs sont visibles dans les journaux applicatifs. |
| Métriques | Des labels par utilisateur, IP et e-mail permettent d'étudier la cardinalité. |
| Traces | Des attributs et des requêtes SQL synthétiques permettent d'étudier la minimisation. |
| Rétention | Les comptes inactifs et les activités anciennes sont conservés. Les règles de purge restent à mettre en place. |
| Stockage objet | L'export JSON est fonctionnel et conservé dans MinIO. |
| Réseau | Les services partagent le réseau de départ Compose. La segmentation sera réalisée pendant les TP. |
| IAM | Keycloak et Grafana sont disponibles. La délégation OIDC et la séparation des rôles seront configurées au TP7. |
| Chiffrement | Les connexions internes de laboratoire sont en HTTP. Les secrets sont locaux et le chiffrement des échanges fait partie des exercices. |

Le Collector est figé sur la version 0.167.0. Le processor `batch` y fonctionne
encore, bien qu'il soit déprécié. Il reste dans cette V0 pour correspondre au
support du TP4. Lors d'une future mise à niveau, adapter le regroupement des
traces à la configuration prise en charge par la version choisie.

Pour produire du trafic sans modifier les activités métier :

```bash
python3 scripts/generate-traffic.py --users 10 --dry-run
python3 scripts/generate-traffic.py --users 10 --rate 5
```

Le générateur accepte jusqu'à 200 profils. Chaque palier augmente le nombre de
séries de métriques. L'option `--after` permet d'ajouter un nouveau palier.
L'option `--sync` ajoute une activité par profil à chaque exécution. La réserver
aux exercices qui en ont besoin. Les compteurs en mémoire repartent de zéro
après un redémarrage de l'API.

## Recette et maintenance

Depuis `VM`, contrôler l'environnement sans recréer les volumes.

```bash
./tests/check-init.sh
./scripts/check-base.sh
docker compose ps
```

La recette produit une consultation et des traces de test. Elle ne crée ni
activité ni export. Elle vérifie l'état initial attendu des données du TP5.
Les TP peuvent modifier ces attentes. Pour l'instrumentation, le dépôt
contient aussi les tests HTTP et PostgreSQL dans `tests/`.

Pour mettre le laboratoire en pause et reprendre :

```bash
docker compose stop
docker compose start
```

Attendre la disponibilité des composants et relancer la recette. Ne pas
utiliser `docker compose down -v` sur un LAB contenant des données à conserver.
Ne pas afficher les valeurs de `.env` ni la sortie complète de
`docker compose config` dans les comptes rendus.

## Organisation du dépôt

| Dossier | Contenu |
|---|---|
| `api/` | API FastAPI, instrumentation et accès aux stockages |
| `web/` | Application Web et configuration Nginx |
| `db/` | Schéma et données synthétiques |
| `config/` | Configuration des composants et tableaux Grafana |
| `scripts/` | Initialisation, démarrage, trafic et recette |
| `tests/` | Tests automatisés |

Consulter le [guide des scripts](scripts/README.md) pour les détails techniques.
La [licence du projet](../LICENSE) figure à la racine du dépôt. Les composants
tiers conservent leurs licences respectives.
