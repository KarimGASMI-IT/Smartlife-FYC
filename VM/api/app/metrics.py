"""Métriques Prometheus de l'application SmartLife.

Environnement pédagogique utilisant exclusivement
des données synthétiques.
"""

from prometheus_client import Counter, Histogram


SYNC = Counter(
    "smartlife_activity_sync_total",
    "Nombre de synchronisations d'activités.",
    ["user_email", "activity_type"],
)


LOGIN = Counter(
    "smartlife_login_total",
    "Nombre de tentatives de connexion simulées.",
    ["client_ip", "status"],
)


DURATION = Histogram(
    "smartlife_request_duration_seconds",
    "Durée des requêtes HTTP en secondes.",
    ["user_id", "route"],
)


def on_sync(user_email: str, activity_type: str) -> None:
    """Enregistrer une synchronisation réussie."""

    SYNC.labels(
        user_email=user_email,
        activity_type=activity_type,
    ).inc()


def on_login(client_ip: str, success: bool) -> None:
    """Enregistrer une tentative de connexion simulée."""

    LOGIN.labels(
        client_ip=client_ip,
        status="success" if success else "failure",
    ).inc()


def on_request(
    user_id: int,
    route: str,
    seconds: float,
) -> None:
    """Enregistrer la durée d'une requête HTTP."""

    DURATION.labels(
        user_id=str(user_id),
        route=route,
    ).observe(seconds)
