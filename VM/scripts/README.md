# SmartLife V0 • Démarrer et vérifier le LAB

Préparer une VM Ubuntu isolée en suivant les [prérequis du laboratoire](../README.md#prérequis).
Exécuter les commandes depuis le dossier `VM` du dépôt Git. Les interfaces sont liées à la boucle locale.
Les profils et les fuites observables sont synthétiques. Ne saisir aucune
donnée personnelle réelle.

## Sur une VM neuve

```bash
./scripts/start-lab.sh
```

La commande génère les secrets, construit les images locales, démarre les
services, attend leur disponibilité, initialise le compartiment (bucket) des exports et
lance la recette. Au premier démarrage, prévoir le téléchargement des images.
Le fichier `.env` reste local à la VM. Ne jamais le joindre à un rendu.
Si les volumes existent déjà, conserver le fichier associé. La création
de nouveaux secrets ne change pas les mots de passe des bases existantes.

## Sur un LAB déjà démarré

```bash
./tests/check-init.sh
./scripts/check-base.sh
```

Le premier test crée un petit dépôt éphémère, vérifie la génération des quatre
secrets, leur conservation et la migration d'une configuration précédente.
Il ne lit pas le fichier `.env` du LAB.

Le second vérifie les onze services et l'état de départ du TP5. Il lit le
profil fictif 4821, crée de la télémétrie de test et vérifie les données dans
Grafana. Il ne crée ni activité ni export. Le test Grafana lit le mot de passe initial dans
le fichier local `.env`. Ces contrôles s'appliquent à la V0, avant les corrections des TP.

En cas d'échec, consulter `docker compose ps -a`, puis les journaux du service
concerné. Ne jamais publier les secrets ni la sortie complète de
`docker compose config`. Utiliser `docker compose config -q` pour valider.

## Accès par les cinq tunnels SSH locaux

| Interface | Port du poste | Destination sur la VM |
|---|---:|---|
| Web | 18080 | 127.0.0.1:80 |
| API et documentation `/docs` | 18000 | 127.0.0.1:8000 |
| Console MinIO | 19001 | 127.0.0.1:9001 |
| Grafana | 13000 | 127.0.0.1:3000 |
| Keycloak | 18081 | 127.0.0.1:8080 |

Ouvrir http://127.0.0.1:13000/d/smartlife-v0 et
http://127.0.0.1:18081/admin/master/console/ depuis le poste.
Les instructions de connexion sont dans les dossiers
[Grafana](../config/grafana/README.md) et [Keycloak](../config/keycloak/README.md).

## Trafic facultatif

```bash
python3 scripts/generate-traffic.py --users 10 --dry-run
python3 scripts/generate-traffic.py --users 10
```

Réserver les paliers suivants au TP de cardinalité. L'option `--sync`
enregistre une nouvelle activité pour chaque profil à chaque exécution.
