"""API SmartLife-FYC - Laboratoire pedagogique v0."""

import psycopg
from fastapi import FastAPI, HTTPException, Query

from app.database import get_connection
from app.schemas import ActivityCreate


app = FastAPI(
    title="SmartLife API",
    description=(
        "API pedagogique de suivi du bien-etre. "
        "Toutes les donnees sont fictives. "
        "Ne pas utiliser en production."
    ),
    version="0.1.0",
)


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
            detail="Database unavailable",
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
            detail="User not found",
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
def create_activity(activity: ActivityCreate):

    with get_connection() as conn:

        user = conn.execute(
            "SELECT id FROM users WHERE id = %s",
            (activity.user_id,),
        ).fetchone()

        if user is None:
            raise HTTPException(
                status_code=404,
                detail="User not found",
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

    return row


# Intégration du service d'export.
from app.exports import router as exports_router

app.include_router(exports_router)


# Journalisation applicative SmartLife.
from app.logging_config import log_request

app.middleware("http")(log_request)
