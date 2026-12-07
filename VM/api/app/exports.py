"""Export des données personnelles fictives de SmartLife."""

import json
from datetime import datetime, timezone
from uuid import uuid4

import psycopg
from fastapi import APIRouter, HTTPException, Response
from fastapi.encoders import jsonable_encoder
from minio.error import MinioException
from urllib3.exceptions import HTTPError

from app.database import get_connection
from app.storage import store_export, read_export


router = APIRouter(tags=["Exports"])


@router.post(
    "/users/{user_id}/exports",
    status_code=201,
    summary="Exporter les données d'un utilisateur",
    response_class=Response,
)
def export_user_data(user_id: int):
    try:
        with get_connection() as conn:
            conn.execute(
                "SET TRANSACTION ISOLATION LEVEL REPEATABLE READ"
            )

            user = conn.execute(
                "SELECT * FROM users WHERE id = %s",
                (user_id,),
            ).fetchone()

            if user is None:
                raise HTTPException(
                    status_code=404,
                    detail="Utilisateur introuvable",
                )

            activities = conn.execute(
                """
                SELECT *
                FROM activity_events
                WHERE user_id = %s
                ORDER BY created_at DESC, id DESC
                """,
                (user_id,),
            ).fetchall()

    except psycopg.Error:
        raise HTTPException(
            status_code=503,
            detail="Base de données indisponible",
        )

    export_id = uuid4().hex

    report = {
        "application": "SmartLife",
        "export_id": export_id,
        "exported_at": datetime.now(timezone.utc),
        "synthetic_data": True,
        "profile": user,
        "activity_count": len(activities),
        "activities": activities,
    }

    content = json.dumps(
        jsonable_encoder(report),
        ensure_ascii=False,
        indent=2,
    ).encode("utf-8")

    filename = f"smartlife-{user_id}-{export_id}.json"
    object_name = f"users/{user_id}/{filename}"

    try:
        store_export(object_name, content)
        downloaded_content = read_export(object_name)

    except (MinioException, HTTPError, OSError):
        raise HTTPException(
            status_code=503,
            detail="Service de stockage indisponible",
        )

    return Response(
        content=downloaded_content,
        status_code=201,
        media_type="application/json",
        headers={
            "Content-Disposition":
                f'attachment; filename="{filename}"',
            "X-Export-Object": object_name,
            "Cache-Control": "no-store",
        },
    )
