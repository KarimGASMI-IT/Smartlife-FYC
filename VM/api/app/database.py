"""Gestion des connexions PostgreSQL."""

import os

import psycopg
from psycopg.rows import dict_row

from app.db_tracing import TracedCursor


def get_connection():
    return psycopg.connect(
        host=os.getenv("POSTGRES_HOST", "postgres"),
        port=int(os.getenv("POSTGRES_PORT", "5432")),
        dbname=os.environ["POSTGRES_DB"],
        user=os.environ["POSTGRES_USER"],
        password=os.environ["POSTGRES_PASSWORD"],
        connect_timeout=5,
        row_factory=dict_row,
        cursor_factory=TracedCursor,
    )
