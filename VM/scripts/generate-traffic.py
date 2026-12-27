#!/usr/bin/env python3
"""Trafic synthétique SmartLife pour le TP3. Exécuter sur la VM du laboratoire.

Exemples depuis le répertoire VM :
    python3 scripts/generate-traffic.py --users 10 --dry-run
    python3 scripts/generate-traffic.py --users 10
    python3 scripts/generate-traffic.py --users 10 --sync
    python3 scripts/generate-traffic.py --after 10 --users 50 --sync

--users indique le palier à atteindre. --after indique le nombre de premiers profils à ignorer.
Une nouvelle exécution avec --sync ajoute de nouvelles activités dans PostgreSQL.
"""

import argparse
import json
import sys
import time
from datetime import datetime, timedelta, timezone
from http.client import HTTPConnection, HTTPException

# Plage de démonstration vérifiée dans db/02-seed.sql et api/app/lab_profiles.py.
FIRST_ID = 4821
MAX_PROFILES = 200


class LabAPI:
    """Nginx local uniquement. Aucune redirection ni répétition automatique."""

    def __init__(self, rate):
        self.interval = 1 / rate
        self.next_call = 0.0

    def call(self, path, payload=None, expected=200):
        method = "POST" if payload is not None else "GET"
        body = json.dumps(payload) if payload is not None else None
        headers = {"Accept": "application/json"}
        if body is not None:
            headers["Content-Type"] = "application/json"
        time.sleep(max(0, self.next_call - time.monotonic()))
        self.next_call = time.monotonic() + self.interval
        conn = HTTPConnection("127.0.0.1", 80, timeout=8)
        try:
            conn.request(method, "/api" + path, body=body, headers=headers)
            response = conn.getresponse()
            if response.status != expected:
                raise RuntimeError(f"{method} {path} — HTTP {response.status}, attendu {expected}")
            return json.loads(response.read())
        finally:
            conn.close()

    def check_lab(self):
        identity = self.call("/")
        if (identity.get("application") != "SmartLife"
                or identity.get("environment") != "LAB"
                or identity.get("synthetic_data") is not True):
            raise RuntimeError("Cette API ne confirme pas le mode LAB synthétique.")
        health = self.call("/health")
        if health.get("status") != "ok" or health.get("database") != "connected":
            raise RuntimeError("API ou base de données indisponible.")


def check_profile(profile, uid):
    email = "j.martin@example.com" if uid == FIRST_ID else f"user{uid}@example.com"
    if (profile.get("id") != uid or profile.get("email") != email
            or profile.get("anonymized_at", "absent") is not None):
        raise RuntimeError(f"Profil {uid} inattendu ou anonymisé.")
    last = datetime.fromisoformat(profile["last_activity_at"])
    # Seuil conservateur pour préserver les comptes inactifs du TP5.
    if last.tzinfo is None or last < datetime.now(timezone.utc) - timedelta(days=730):
        raise RuntimeError(f"Profil {uid} inactif ou date sans fuseau horaire.")


def new_activity(uid):
    i = uid - FIRST_ID + 1
    return {
        "user_id": uid,
        "steps": 5000 + (i * 37) % 6000,
        "distance_km": round(3.75 + ((i * 37) % 6000) * 0.00075, 2),
        "calories": 250 + i % 200,
        "sleep_minutes": 390 + i % 100,
        "weight_kg": round(55 + i / 10, 1),
        "heart_rate_avg": 60 + i % 25,
        "sleep_score": 65 + i % 30,
    }


def play_profile(api, index, sync):
    uid = FIRST_ID + index - 1
    check_profile(api.call(f"/users/{uid}"), uid)
    history = api.call(f"/activities?user_id={uid}&limit=1")
    if not isinstance(history, list) or not history or history[0]["user_id"] != uid:
        raise RuntimeError(f"Historique inattendu pour le profil {uid}.")

    # Un échec simulé sur cinq. L'API doit accepter les deux scénarios.
    outcome = "failure" if index % 5 == 0 else "success"
    result = api.call("/lab/simulate-login", {"user_id": uid, "outcome": outcome})
    if result.get("simulated") is not True or result.get("outcome") != outcome:
        raise RuntimeError(f"Simulation de connexion non confirmée pour {uid}.")
    if sync:
        activity = api.call("/activities", new_activity(uid), expected=201)
        if activity.get("user_id") != uid or activity.get("event_type") != "daily_sync":
            raise RuntimeError(f"Réponse de synchronisation inattendue pour {uid}.")
    return outcome


def main():
    parser = argparse.ArgumentParser(description="Générer du trafic sur la VM SmartLife.")
    parser.add_argument("--users", type=int, required=True, help="Palier final, de 1 à 200.")
    parser.add_argument("--after", type=int, default=0, help="Nombre de premiers profils à ignorer.")
    parser.add_argument("--rate", type=int, default=5, help="Requêtes par seconde, de 1 à 10.")
    parser.add_argument("--dry-run", action="store_true", help="Afficher le plan sans effectuer d'appel HTTP.")
    parser.add_argument("--sync", action="store_true",
                        help="Ajouter une activité et actualiser chaque profil sélectionné.")
    args = parser.parse_args()
    if not 0 <= args.after < args.users <= MAX_PROFILES:
        parser.error("Il faut 0 <= after < users <= 200.")
    if not 1 <= args.rate <= 10:
        parser.error("Le débit doit être compris entre 1 et 10.")
    count = args.users - args.after
    if count == 1:
        print(f"1 profil, identifiant {FIRST_ID + args.after}.")
    else:
        print(f"{count} profils, identifiants {FIRST_ID + args.after} à {FIRST_ID + args.users - 1}.")
    print(f"Plan de {count * (3 + args.sync)} requêtes métier et 2 contrôles à {args.rate} req/s.")
    print(f"Activités à créer dans PostgreSQL : {count if args.sync else 0}.")
    if args.dry_run:
        print("Aperçu terminé. Aucun appel HTTP.")
        return 0

    completed = failures = 0
    api = LabAPI(args.rate)
    try:
        api.check_lab()
        for index in range(args.after + 1, args.users + 1):
            outcome = play_profile(api, index, args.sync)
            failures += int(outcome == "failure")
            completed += 1
            if completed % 10 == 0 or completed == count:
                print(f"Profils traités : {completed}/{count}", flush=True)
    except (OSError, HTTPException, RuntimeError, ValueError, KeyError,
            TypeError, AttributeError, KeyboardInterrupt) as exc:
        print(f"Arrêt. Nombre de profils intégralement traités : {completed}. {exc}", file=sys.stderr)
        if args.sync:
            print("Vérifier la dernière activité avant de relancer le script.", file=sys.stderr)
        return 1
    print(f"Connexions simulées : {completed - failures} réussites, {failures} échecs prévus.")
    print(f"Synchronisations confirmées : {completed if args.sync else 0}.")
    print("TRAFIC SMARTLIFE : OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
