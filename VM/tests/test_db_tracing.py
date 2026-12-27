"""Recette FastAPI et psycopg sur une base de test jetable, sans Collector."""

import asyncio
import os
from unittest.mock import patch

import psycopg
from fastapi import FastAPI, Response
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from opentelemetry.trace import SpanKind, StatusCode

from app.database import get_connection
from app.db_tracing import db_tracer
from app.http_tracing import TraceRequests, tracing_lifespan
from app.tracing import create_tracer_provider
from test_http_tracing import call


async def check_database():
    if (os.getenv("POSTGRES_HOST"), os.getenv("POSTGRES_DB")) != (
        "127.0.0.1", "smartlife_trace_test"
    ):
        raise RuntimeError("Utiliser le serveur temporaire de check-db-tracing.sh.")

    exporter = InMemorySpanExporter()
    with patch.dict(os.environ, {"OTEL_TRACES_SAMPLER": "parentbased_always_on"}):
        provider = create_tracer_provider(exporter)
    app = FastAPI(lifespan=tracing_lifespan)
    app.add_middleware(TraceRequests)

    @app.get("/health")
    def health():
        with get_connection() as conn:
            return conn.execute("SELECT 1 AS ok").fetchone()

    @app.get("/users")
    def users(email: str):
        with get_connection() as conn:
            conn.execute("CREATE TEMP TABLE users (id int, email text)")
            conn.execute("INSERT INTO users VALUES (%s, %s)", (4821, email))
            with conn.cursor() as cur:
                row = cur.execute(
                    "SELECT id FROM users WHERE email = %s", (email,)
                ).fetchone()
            assert row == {"id": 4821}
            return row

    @app.post("/activities", status_code=201)
    def sync():
        with get_connection() as conn:
            conn.execute("CREATE TEMP TABLE users (id int, score int)")
            conn.execute("CREATE TEMP TABLE activity_events (id int, user_id int)")
            conn.execute("INSERT INTO users VALUES (4821, 0)")
            row = conn.execute("SELECT id FROM users WHERE id = %s", (4821,)).fetchone()
            assert row == {"id": 4821}
            cur = conn.execute(
                "INSERT INTO activity_events (id, user_id) VALUES (%s, %s) RETURNING id",
                (1, 4821),
            )
            assert cur.fetchone() == {"id": 1}
            assert conn.execute(
                "UPDATE users SET score = %s WHERE id = %s", (82, 4821)
            ).rowcount == 1
            return conn.execute(
                "SELECT id FROM activity_events WHERE user_id = %s", (4821,)
            ).fetchall()

    @app.get("/error")
    def error():
        try:
            with get_connection() as conn:
                conn.execute("SELECT CAST(%s AS integer)", ("test-canary",))
        except psycopg.errors.InvalidTextRepresentation:
            return Response(status_code=503)
        raise AssertionError("L'erreur PostgreSQL doit remonter.")

    def children(tid):
        assert provider.force_flush(timeout_millis=5000)
        spans = [s for s in exporter.get_finished_spans() if s.context.trace_id == int(tid, 16)]
        parent, = [s for s in spans if s.kind == SpanKind.SERVER]
        sql = [s for s in spans if s.kind == SpanKind.CLIENT]
        assert sql and all(s.parent.span_id == parent.context.span_id for s in sql)
        assert all(s.attributes["db.system.name"] == "postgresql" for s in sql)
        return sql

    with patch("app.http_tracing.create_tracer_provider", return_value=provider):
        async with app.router.lifespan_context(app):
            assert await call(app, "/health") == (200, None)
            assert provider.force_flush() and not exporter.get_finished_spans()
            print("PostgreSQL accessible, /health sans span : OK")

            known, unknown = await asyncio.gather(
                call(app, "/users", "email=j.martin%40example.com"),
                call(app, "/users", "email=test-canary%40example.net"),
            )
            assert known[0] == unknown[0] == 200 and known[1] != unknown[1]
            demo = children(known[1])[-1]
            assert demo.name == "SELECT users"
            assert demo.attributes["smartlife.query.synthetic"] is True
            assert "'j.martin@example.com'" in demo.attributes["db.query.text"]
            assert all("db.query.text" not in s.attributes for s in children(unknown[1]))
            print("Traces concurrentes séparées et exemple du TP4 : OK")

            status, tid = await call(app, "/activities", method="POST")
            assert status == 201
            sql = children(tid)
            assert [s.name for s in sql[-4:]] == [
                "SELECT users", "INSERT activity_events", "UPDATE users",
                "SELECT activity_events",
            ]
            assert "'4821'" in sql[-1].attributes["db.query.text"]
            print("SELECT, INSERT, UPDATE et lien HTTP → SQL : OK")

            status, tid = await call(app, "/error")
            assert status == 503
            failed, = children(tid)
            assert failed.status.status_code == StatusCode.ERROR
            assert failed.attributes["error.type"] == "InvalidTextRepresentation"
            assert not failed.events
            assert all("test-canary" not in s.to_json() for s in exporter.get_finished_spans())
            assert db_tracer.get() is None
            print("Exception transmise et valeur témoin absente des traces : OK")
    print("TRACES POSTGRESQL SMARTLIFE : OK")


if __name__ == "__main__":
    asyncio.run(check_database())
