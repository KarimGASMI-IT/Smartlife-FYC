# Keycloak dans le laboratoire SmartLife V0

Keycloak fonctionne en mode développement sur la VM isolée. Sa base de fichiers H2
réside dans le volume Docker `keycloak_data`. Le serveur reste indépendant de
PostgreSQL et des profils métier fictifs. Cette configuration est réservée au LAB.

## Premier démarrage

Depuis `VM`, créer le fichier local `.env` avec `scripts/init-env.sh` s'il manque,
puis exécuter les deux initialisations avant la première commande Compose.

```bash
python3 scripts/init-grafana.py
python3 scripts/init-keycloak.py
docker compose up -d --build
```

Pour ajouter uniquement Keycloak à la V0 déjà démarrée, après initialisation,
utiliser `docker compose up -d --no-deps --wait --wait-timeout 240 keycloak`.
Quand l'API et Keycloak fonctionnent, lancer `python3 tests/check-keycloak.py`.
Le contrôle ne demande aucun jeton et ne crée aucun utilisateur.

## Accès à la console

Rediriger par SSH le port local 18081 vers 127.0.0.1:8080 de la VM.
Ouvrir http://127.0.0.1:18081/admin/master/console/ dans le navigateur du poste.
Conserver ce nom et ce port pour les redirections. Depuis les conteneurs,
le service répond sur http://keycloak:8080. Le port de gestion 9000 reste interne.

Le compte temporaire de démarrage du realm `master` est `admin`.
Pour consulter son mot de passe initial en privé sur la VM, exécuter
`python3 scripts/init-keycloak.py --show`. Exclure le terminal des captures.
La valeur n'est appliquée qu'à l'initialisation de la base. La changer dans
`.env` ne réinitialise pas un compte existant. Ne pas supprimer le volume pour
récupérer un accès. Lors de la mise en place de l’administration permanente,
valider un compte de remplacement avant de retirer le compte temporaire.

## État de départ du TP7

La V0 conserve la connexion locale de Grafana. L'apprenant crée le realm
`smartlife`, les rôles et les utilisateurs de démonstration, déclare le client
Grafana, configure le mappage et teste la délégation OIDC pendant le TP.
Les comptes de démonstration de SmartLife ne sont pas des administrateurs Keycloak.
