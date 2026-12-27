# SmartLife-FYC — Laboratoire V0

Projet FYC du Mastère Systèmes, Réseaux et Cloud Computing. Le laboratoire accompagne
le parcours « Observabilité, sécurité et minimisation des données : concevoir
sans surcollecter ». L'application simule un espace de suivi du bien-être et
l'export de données personnelles fictives.

> **Laboratoire pédagogique isolé.** La V0 contient des défauts intentionnels
> qui servent de point de départ aux TP. Utiliser uniquement des données
> synthétiques et conserver les interfaces sur la boucle locale. Ne pas
> déployer cette configuration en production ni l'exposer à Internet.

## Prérequis

- Ubuntu 24.04 LTS ou 26.04 LTS sur une VM x86-64 isolée, avec 4 vCPU.
- 12 à 16 Gio de RAM et environ 100 Gio de disque conseillés. Le laboratoire de
  référence dispose de 12 Go de RAM et de 100 Go de disque.
- Accès réseau pour télécharger les images et compiler MinIO.
- Accès SSH depuis le poste de travail et autorisation d'utiliser Docker dans la VM.

### Préparer une VM Ubuntu vierge

Sur la VM, installer en premier lieu les outils nécessaires au laboratoire :

```bash
sudo apt update
sudo apt install -y ca-certificates curl git python3 jq util-linux
```

Installer ensuite Docker Engine et le module Docker Compose depuis le
[dépôt officiel Docker pour Ubuntu](https://docs.docker.com/engine/install/ubuntu/#install-using-the-apt-repository) :

```bash
sudo install -d -m 0755 /etc/apt/keyrings
sudo curl -fsSL https://download.docker.com/linux/ubuntu/gpg \
    -o /etc/apt/keyrings/docker.asc
sudo chmod a+r /etc/apt/keyrings/docker.asc

sudo tee /etc/apt/sources.list.d/docker.sources >/dev/null <<EOF
Types: deb
URIs: https://download.docker.com/linux/ubuntu
Suites: $(. /etc/os-release && echo "${UBUNTU_CODENAME:-$VERSION_CODENAME}")
Components: stable
Architectures: $(dpkg --print-architecture)
Signed-By: /etc/apt/keyrings/docker.asc
EOF

sudo apt update
sudo apt install -y docker-ce docker-ce-cli containerd.io \
    docker-buildx-plugin docker-compose-plugin
sudo systemctl enable --now docker
sudo usermod -aG docker "$USER"
```

Fermer puis rouvrir la session SSH pour appliquer l'appartenance au groupe
`docker`. Ce groupe confère des privilèges équivalents à ceux de root :
réserver cette configuration à la VM isolée du laboratoire. Pour utiliser
`newgrp docker` sur Ubuntu 26.04, installer au besoin le paquet
`util-linux-extra`.

Avant de continuer, vérifier les prérequis sans `sudo` :

```bash
docker version
docker compose version
```

Les informations du client **et du serveur** Docker doivent être affichées.
Si le serveur est inaccessible en raison des permissions, rouvrir la session
SSH avant de relancer les commandes.

## Validation de la reproductibilité

Le 27 décembre 2026, la V0 au commit `73557ff` a été installée avec succès
sur une VM Ubuntu 26.04 LTS vierge, équipée initialement de SSH.

| Vérification | Résultat observé |
|---|---|
| Docker Engine | 29.10.2 |
| Docker Compose | 5.8.1 |
| Premier démarrage et recette | 8 min 15 s |
| Services opérationnels | 11 sur 11 |
| Volumes Docker créés | 9 |
| Contrôles de la recette | 13 réussis, aucun échec |
| Données de départ | 1 000 utilisateurs, 40 comptes inactifs, 0 compte anonymisé, 6 800 activités anciennes |

La durée indiquée concerne `start-lab.sh`, après l'installation des
prérequis et le transfert du dépôt. Elle dépend du débit réseau, des
ressources de la VM et de la compilation de MinIO.

## Architecture

```mermaid
flowchart TD
    W["Navigateur / SSH"] --> N["Nginx • application web"]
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

Depuis la page GitHub du projet, copier l'URL de clonage. Dans la VM, remplacer
`URL_DU_DEPOT` ci-dessous par cette adresse, puis exécuter :

```bash
mkdir -p ~/projects
cd ~/projects
git clone URL_DU_DEPOT SmartLife-FYC
cd SmartLife-FYC/VM
./scripts/start-lab.sh
```

Le script prépare le fichier local `.env`, génère les secrets manquants,
construit les images locales, démarre Compose, initialise le compartiment
(bucket) MinIO et exécute les contrôles de disponibilité et d'intégration. Le premier lancement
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
| Application web | 18080 | 127.0.0.1:80 | http://127.0.0.1:18080 |
| API FastAPI | 18000 | 127.0.0.1:8000 | http://127.0.0.1:18000/docs |
| Console MinIO | 19001 | 127.0.0.1:9001 | http://127.0.0.1:19001 |
| Grafana | 13000 | 127.0.0.1:3000 | http://127.0.0.1:13000 |
| Keycloak | 18081 | 127.0.0.1:8080 | http://127.0.0.1:18081/admin/master/console/ |

Les autres services techniques restent consultables depuis la VM et à travers
les interfaces qui les utilisent. Le port local du poste pour Keycloak doit
rester 18081 afin de correspondre à l'adresse OIDC configurée.

Utiliser les identifiants locaux définis dans `.env` pour MinIO et le compte
initial `admin` pour Grafana et Keycloak. Voir les guides
[Grafana](config/grafana/README.md) et [Keycloak](config/keycloak/README.md).
Ne jamais copier les secrets dans un rendu ou une capture.

Deux tableaux de bord sont préconfigurés dans Grafana :

- [SmartLife • Vue d’ensemble](http://127.0.0.1:13000/d/smartlife-v0)
- [SmartLife • Cardinalité des métriques](http://127.0.0.1:13000/d/smartlife-cardinalite)

## Données et exercices

Le jeu de données initial contient 1 000 utilisateurs fictifs, dont 40 comptes
inactifs, et 13 520 événements d'activité synthétiques. Parmi ces événements,
6 800 sont anciens et réservés au TP sur la rétention. Les dates sont calculées à partir
du premier démarrage.

| Thème | État de départ volontaire de la V0 |
|---|---|
| Journaux | Des adresses e-mail, des adresses IP et des jetons fictifs sont visibles dans les journaux applicatifs. |
| Métriques | Des étiquettes (labels) par utilisateur, adresse IP et adresse e-mail permettent d'étudier la cardinalité. |
| Traces | Des attributs et des requêtes SQL synthétiques permettent d'étudier la minimisation. |
| Rétention | Les comptes inactifs et les activités anciennes sont conservés. Les règles de purge restent à mettre en place. |
| Stockage objet | L'export JSON est fonctionnel et conservé dans MinIO. |
| Réseau | Les services partagent le réseau initial de Compose. La segmentation sera réalisée pendant les TP. |
| IAM | Keycloak et Grafana sont disponibles. La délégation OIDC et la séparation des rôles seront configurées au TP7. |
| Chiffrement | Les échanges HTTP et OTLP du laboratoire ne sont pas chiffrés. Les secrets sont locaux et le chiffrement des échanges fait partie des exercices. |

Le Collector est figé sur la version 0.167.0. Le processeur `batch` y fonctionne
encore, bien qu'il soit déprécié. Il reste dans cette V0 pour correspondre au
support du TP4. Lors d'une future mise à niveau, adapter le regroupement des
traces à la configuration prise en charge par la version choisie.

Pour produire du trafic sans modifier les activités métier :

```bash
python3 scripts/generate-traffic.py --users 10 --dry-run
python3 scripts/generate-traffic.py --users 10 --rate 5
```

Le générateur accepte jusqu'à 200 profils. Chaque palier inédit augmente le
nombre de séries de métriques. L'option `--users` indique le palier à atteindre
et `--after` le nombre de premiers profils à ignorer.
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

La recette consulte un profil fictif et produit des traces de test. Elle ne
crée ni activité ni export. Elle vérifie les 1 000 utilisateurs, les 40 comptes
inactifs réservés au TP5, l'absence de comptes anonymisés et la présence
d'activités anciennes.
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
| `web/` | Application web et configuration Nginx |
| `db/` | Schéma et données synthétiques |
| `config/` | Configuration des composants et tableaux Grafana |
| `scripts/` | Initialisation, démarrage, trafic et recette |
| `tests/` | Tests automatisés |

Consulter le [guide des scripts](scripts/README.md) pour les détails techniques.
La [licence du projet](../LICENSE) figure à la racine du dépôt. Les composants
tiers conservent leurs licences respectives.
