"""Profils synthétiques utilisés par le laboratoire SmartLife.

Les profils reproduisent les données générées par VM/db/02-seed.sql.
La simulation est limitée aux 200 premiers utilisateurs.
Les comptes inactifs destinés au TP5 sont exclus.
"""


FIRST_USER_ID = 4821
PROFILE_COUNT = 200

LAST_USER_ID = FIRST_USER_ID + PROFILE_COUNT - 1


METRIC_PROFILES = {
    str(uid): {
        "email": (
            "j.martin@example.com"
            if uid == 4821
            else f"user{uid}@example.com"
        ),
        "ip": f"192.0.2.{1 + (uid - 4820) % 254}",
    }
    for uid in range(FIRST_USER_ID, LAST_USER_ID + 1)
}
