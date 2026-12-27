# Grafana • SmartLife V0

Depuis le dossier `VM`, lancer `./scripts/start-lab.sh` pour une installation
complète. Le script appelle `./scripts/init-env.sh` pour préparer les quatre
secrets du LAB. Conserver le fichier local `.env` en mode 600.
Le compte initial est `admin`. Son mot de passe initial figure dans la variable
`GRAFANA_ADMIN_PASSWORD`. Modifier cette variable ne réinitialise pas un compte existant.
Les données Grafana persistent dans le volume `grafana_data`.

Sur la VM, ouvrir http://127.0.0.1:3000/d/smartlife-v0.
Depuis le poste de travail, utiliser une redirection SSH locale du port 13000
vers 127.0.0.1:3000 sur la VM, puis ouvrir http://127.0.0.1:13000/d/smartlife-v0.
Le second tableau se trouve sous `/d/smartlife-cardinalite`.
Les sources et les tableaux de bord sont préconfigurés depuis ce dossier.
Pour les exercices, dupliquer un tableau de bord sous un autre nom ou modifier le
fichier JSON versionné.

Quand les services sont prêts, lancer `python3 tests/check-grafana.py`. Le script
lit le mot de passe initial dans le fichier local `.env`. Le test lit le profil fictif 4821 et vérifie les trois sources
via Grafana. Il ne crée aucune activité. Le tableau de cardinalité dépend du trafic
généré depuis le démarrage de l'API. Une série absente peut correspondre à un exercice
qui n'a pas encore été exécuté. La présence de données synthétiques dans la télémétrie est intentionnelle pour
les TP. Ce laboratoire est destiné à un usage local.
