"""Tester le middleware HTTP en mémoire, sans réseau ni base de données."""

import asyncio
import os
from unittest.mock import patch

from fastapi import FastAPI, Request, Response
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from opentelemetry.trace import SpanKind, StatusCode

from app.http_tracing import TraceRequests, tracing_lifespan
from app.tracing import create_tracer_provider


async def call(app, path, query="", method="GET", headers=()):
    """Appeler directement l'application ASGI."""
    messages = []
    sent = False

    async def receive():
        nonlocal sent
        if not sent:
            sent = True
            return {"type": "http.request", "body": b"", "more_body": False}
        await asyncio.Event().wait()

    async def send(message):
        messages.append(message)

    await app({
        "type": "http", "asgi": {"version": "3.0", "spec_version": "2.4"},
        "http_version": "1.1", "method": method, "scheme": "http",
        "path": path, "raw_path": path.encode(), "root_path": "",
        "query_string": query.encode(), "headers": list(headers),
        "server": ("smartlife.test", 80), "client": ("192.0.2.1", 10000),
    }, receive, send)
    start = messages[0]
    return start["status"], dict(start["headers"]).get(b"x-trace-id")


async def check_http():
    exporter = InMemorySpanExporter()
    # Le test doit rester reproductible même si l'hôte échantillonne les traces.
    with patch.dict(os.environ, {"OTEL_TRACES_SAMPLER": "parentbased_always_on"}):
        provider = create_tracer_provider(exporter)
    app = FastAPI(lifespan=tracing_lifespan)
    app.add_middleware(TraceRequests)

    @app.middleware("http")
    async def pass_through(request, call_next):
        return await call_next(request)

    @app.get("/health")
    @app.get("/metrics")
    @app.get("/users")
    @app.get("/activities")
    def ok():
        return {}

    @app.get("/users/{user_id}")
    def user(user_id: int):
        with app.state.tracer.start_as_current_span("lecture simulée"):
            return {"id": user_id}

    @app.post("/activities", status_code=201)
    def sync(request: Request):
        request.state.sync_user_id = 4821
        return {}

    @app.get("/unavailable")
    def unavailable():
        return Response(status_code=503)

    @app.get("/broken")
    def broken():
        raise RuntimeError("test-canary")

    def spans():
        assert provider.force_flush(timeout_millis=5000)
        return exporter.get_finished_spans()

    with patch("app.http_tracing.create_tracer_provider", return_value=provider):
        async with app.router.lifespan_context(app):
            for path in ("/health", "/metrics"):
                assert await call(app, path) == (200, None)
            assert not spans()
            print("Exclusion de /health et /metrics : OK")

            tid = "1234567890abcdef1234567890abcdef"
            parent = "0123456789abcdef"
            code, returned = await call(app, "/users/4821", headers=[
                (b"traceparent", f"00-{tid}-{parent}-01".encode()),
                (b"authorization", b"Bearer test-canary"),
            ])
            assert code == 200 and returned == tid.encode()
            child, server = spans()
            assert server.kind == SpanKind.SERVER
            assert server.parent.span_id == int(parent, 16)
            assert server.context.trace_id == child.context.trace_id == int(tid, 16)
            assert child.parent.span_id == server.context.span_id
            assert server.name == "GET /users/{user_id}"
            assert server.attributes["user.id"] == "4821"
            print("Contexte entrant, X-Trace-ID et lien parent-enfant : OK")

            await call(app, "/users", "email=j.martin%40example.com&other=test-canary")
            attrs = spans()[-1].attributes
            assert attrs["user.id"] == "4821"
            assert attrs["url.full"] == "http://smartlife.test/users?email=j.martin%40example.com"
            await call(app, "/users", "email=test-canary%40example.net")
            assert "url.full" not in spans()[-1].attributes
            assert "user.id" not in spans()[-1].attributes
            await call(app, "/activities", "user_id=4822")
            assert spans()[-1].attributes["user.id"] == "4822"
            assert (await call(app, "/activities", method="POST"))[0] == 201
            assert spans()[-1].attributes["user.id"] == "4821"
            await call(app, "/users/5781")
            assert "user.id" not in spans()[-1].attributes
            print("Profils de démonstration et synchronisation simulée : OK")

            assert (await call(app, "/test-canary"))[0] == 404
            assert spans()[-1].attributes["http.response.status_code"] == 404
            assert (await call(app, "/unavailable"))[0] == 503
            assert spans()[-1].status.status_code == StatusCode.ERROR
            try:
                await call(app, "/broken")
            except RuntimeError as error:
                assert str(error) == "test-canary"
            else:
                raise AssertionError("L'exception doit remonter jusqu'à FastAPI.")
            assert spans()[-1].status.status_code == StatusCode.ERROR
            assert all("test-canary" not in s.to_json() for s in spans())
            print("Statuts 404 et 503 et absence des valeurs témoins : OK")

    print("TRACES HTTP SMARTLIFE : OK")


def test_http():
    asyncio.run(check_http())


if __name__ == "__main__":
    test_http()
