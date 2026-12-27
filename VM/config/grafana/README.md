# Grafana • SmartLife V0

Depuis le dossier `VM`, après la création du fichier `.env` par `scripts/init-env.sh`,
lancer `python3 scripts/init-grafana.py` puis `docker compose up -d`.
Le script ajoute uniquement la variable manquante. Conserver le fichier local en mode 600.
Le compte initial est `admin`. Son mot de passe initial figure dans la variable
`GRAFANA_ADMIN_PASSWORD`. Modifier cette variable ne réinitialise pas un compte existant.
Les données Grafana persistent dans le volume `grafana_data`.

Sur la VM, ouvrir http://127.0.0.1:3000/d/smartlife-v0.
Depuis le poste de travail, utiliser une redirection SSH locale du port 13000
vers 127.0.0.1:3000 sur la VM, puis ouvrir http://127.0.0.1:13000/d/smartlife-v0.
Le second tableau se trouve sous `/d/smartlife-cardinalite`.
Les sources et les tableaux sont provisionnés depuis ce dossier. Pour les exercices,
dupliquer un tableau sous un autre nom ou modifier le JSON versionné.

Quand les services sont prêts, lancer `python3 tests/check-grafana.py` avec le
mot de passe initial. Le test lit le profil fictif 4821 et vérifie les trois sources
via Grafana. Il ne crée aucune activité. Le tableau de cardinalité dépend du trafic
généré depuis le démarrage de l'API. Une série absente peut correspondre à un exercice
qui n'a pas encore été exécuté. Les données synthétiques visibles restent volontaires
pour les TP. Ce laboratoire est destiné à un usage local.
