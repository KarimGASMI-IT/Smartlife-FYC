"""API SmartLife-FYC — Laboratoire pédagogique V0."""

import psycopg
from fastapi import Request, Response
from fastapi import FastAPI, HTTPException, Query

from app.database import get_connection
from app.http_tracing import TraceRequests, tracing_lifespan
from app.schemas import ActivityCreate


app = FastAPI(
    lifespan=tracing_lifespan,
    title="SmartLife API",
    description=(
        "API pédagogique de suivi du bien-être. "
        "Toutes les données sont fictives. "
        "Ne pas utiliser en production."
    ),
    version="0.1.0",
)

app.add_middleware(TraceRequests)


@app.get("/")
def root():
    return {
        "application": "SmartLife",
        "version": "0.1.0",
        "environment": "LAB",
        "synthetic_data": True,
    }


@app.get("/health")
def health():
    try:
        with get_connection() as conn:
            conn.execute("SELECT 1")

        return {
            "status": "ok",
            "database": "connected",
        }

    except psycopg.Error:
        raise HTTPException(
            status_code=503,
            detail="Base de données indisponible",
        )


@app.get("/users")
def list_users(
    email: str | None = None,
    limit: int = Query(default=20, ge=1, le=100),
):
    with get_connection() as conn:
        if email is not None:
            rows = conn.execute(
                """
                SELECT *
                FROM users
                WHERE email = %s
                ORDER BY id
                LIMIT %s
                """,
                (email, limit),
            ).fetchall()

        else:
            rows = conn.execute(
                """
                SELECT *
                FROM users
                ORDER BY id
                LIMIT %s
                """,
                (limit,),
            ).fetchall()

    return rows


@app.get("/users/{user_id}")
def get_user(user_id: int):
    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM users WHERE id = %s",
            (user_id,),
        ).fetchone()

    if row is None:
        raise HTTPException(
            status_code=404,
            detail="Utilisateur introuvable",
        )

    return row


@app.get("/activities")
def list_activities(
    user_id: int,
    limit: int = Query(default=30, ge=1, le=500),
):
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT *
            FROM activity_events
            WHERE user_id = %s
            ORDER BY created_at DESC
            LIMIT %s
            """,
            (user_id, limit),
        ).fetchall()

    return rows


@app.post("/activities", status_code=201)
def create_activity(activity: ActivityCreate, request: Request):

    with get_connection() as conn:

        user = conn.execute(
            "SELECT id FROM users WHERE id = %s",
            (activity.user_id,),
        ).fetchone()

        if user is None:
            raise HTTPException(
                status_code=404,
                detail="Utilisateur introuvable",
            )

        row = conn.execute(
            """
            INSERT INTO activity_events (
                user_id,
                steps,
                distance_km,
                calories,
                sleep_minutes,
                weight_kg,
                heart_rate_avg,
                sleep_score
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            RETURNING *
            """,
            (
                activity.user_id,
                activity.steps,
                activity.distance_km,
                activity.calories,
                activity.sleep_minutes,
                activity.weight_kg,
                activity.heart_rate_avg,
                activity.sleep_score,
            ),
        ).fetchone()

        conn.execute(
            """
            UPDATE users
            SET last_activity_at = now(),
                heart_rate_avg = %s,
                sleep_score = %s
            WHERE id = %s
            """,
            (
                activity.heart_rate_avg,
                activity.sleep_score,
                activity.user_id,
            ),
        )

    request.state.sync_user_id = activity.user_id
    return row


# Intégration du service d'export.
from app.exports import router as exports_router

app.include_router(exports_router)


# Simulation des événements du laboratoire.
from app.simulation import router as simulation_router

app.include_router(simulation_router)


# Journalisation applicative SmartLife.
from app.lab_profiles import METRIC_PROFILES
from app.logging_config import log_request

app.middleware("http")(log_request)


# Instrumentation Prometheus de SmartLife.
from time import perf_counter

from prometheus_client import CONTENT_TYPE_LATEST, generate_latest

from app.metrics import on_request, on_sync


@app.get("/metrics", include_in_schema=False)
def prometheus_metrics():
    """Exposer les métriques au format Prometheus."""

    return Response(
        content=generate_latest(),
        media_type=CONTENT_TYPE_LATEST,
        headers={"Cache-Control": "no-store"},
    )


@app.middleware("http")
async def measure_requests(request: Request, call_next):
    """Mesurer la durée des requêtes applicatives."""

    start = perf_counter()
    response = await call_next(request)
    elapsed = perf_counter() - start

    route = getattr(request.scope.get("route"), "path", None)

    if route in (None, "/health", "/metrics"):
        return response

    raw_id = request.path_params.get("user_id")

    if route == "/activities" and request.method == "GET":
        raw_id = request.query_params.get("user_id")

    # Comptabiliser les synchronisations réussies.
    sync_id = getattr(request.state, "sync_user_id", None)

    if sync_id is not None and response.status_code == 201:
        raw_id = sync_id

        profile = METRIC_PROFILES.get(str(raw_id))

        email = (
            profile["email"]
            if profile
            else "autres@example.com"
        )

        on_sync(email, "daily_sync")

    # Mesurer les durées des requêtes applicatives.
    user_id = 0

    if response.status_code < 400 and str(raw_id) in METRIC_PROFILES:
        user_id = int(raw_id)

    on_request(user_id, route, elapsed)

    return response
