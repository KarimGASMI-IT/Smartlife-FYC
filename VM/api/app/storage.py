"""Gestion du stockage objet SmartLife."""

import os
from io import BytesIO

from minio import Minio
from urllib3 import PoolManager, Timeout


def get_client():
    return Minio(
        os.getenv("MINIO_ENDPOINT", "minio:9000"),
        access_key=os.environ["MINIO_ROOT_USER"],
        secret_key=os.environ["MINIO_ROOT_PASSWORD"],
        secure=False,
        http_client=PoolManager(
            timeout=Timeout(connect=5, read=15),
            retries=False,
        ),
    )


def store_export(object_name: str, content: bytes):
    client = get_client()
    bucket = os.getenv("MINIO_BUCKET", "exports")

    client.put_object(
        bucket_name=bucket,
        object_name=object_name,
        data=BytesIO(content),
        length=len(content),
        content_type="application/json",
    )


def read_export(object_name: str) -> bytes:
    client = get_client()
    bucket = os.getenv("MINIO_BUCKET", "exports")

    response = client.get_object(bucket, object_name)

    try:
        return response.read()
    finally:
        response.close()
        response.release_conn()
