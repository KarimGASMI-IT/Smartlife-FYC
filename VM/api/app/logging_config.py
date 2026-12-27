"""Journalisation applicative du laboratoire SmartLife."""

import logging
import time

from fastapi import Request


logger = logging.getLogger("smartlife-api")
logger.setLevel(logging.INFO)
logger.propagate = False

handler = logging.FileHandler(
    "/var/log/smartlife/smartlife-api.log",
    encoding="utf-8",
)

formatter = logging.Formatter(
    "%(asctime)sZ level=%(levelname)s %(message)s",
    datefmt="%Y-%m-%dT%H:%M:%S",
)

formatter.converter = time.gmtime

handler.setFormatter(formatter)
logger.addHandler(handler)


# Données exclusivement fictives pour les exercices.
DEMO_PROFILES = {
    "4821": {
        "email": "j.martin@example.com",
        "ip": "192.0.2.2",
    },
    "4822": {
        "email": "user4822@example.com",
        "ip": "192.0.2.3",
    },
}

DEMO_TOKEN = "eyJ.smartlife-demo.invalid"


async def log_request(request: Request, call_next):
    started = time.perf_counter()

    response = await call_next(request)

    route = getattr(
        request.scope.get("route"),
        "path",
        "unknown",
    )

    # Exclure les vérifications techniques répétitives.
    if route in ("/health", "/metrics"):
        return response

    duration_ms = (time.perf_counter() - started) * 1000

    user_id = str(request.path_params.get("user_id", ""))

    if route == "/users":
        email = request.query_params.get("email")

        for demo_id, profile in DEMO_PROFILES.items():
            if email == profile["email"]:
                user_id = demo_id
                break

    profile = DEMO_PROFILES.get(user_id)

    if profile:
        # Fuite simulée, volontairement présente dans la V0.
        # Aucun véritable jeton d'authentification n'est lu.
        logger.info(
            "method=%s route=%s status=%s "
            "duration_ms=%.2f user_id=%s email=%s "
            "client_ip=%s authorization=Bearer %s",
            request.method,
            route,
            response.status_code,
            duration_ms,
            user_id,
            profile["email"],
            profile["ip"],
            DEMO_TOKEN,
        )

    else:
        logger.info(
            "method=%s route=%s status=%s duration_ms=%.2f",
            request.method,
            route,
            response.status_code,
            duration_ms,
        )

    return response
