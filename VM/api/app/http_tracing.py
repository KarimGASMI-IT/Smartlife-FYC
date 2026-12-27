"""Traces HTTP de SmartLife. Les attributs du TP4 proviennent du jeu de données fictives."""

from contextlib import asynccontextmanager
from urllib.parse import urlencode

from fastapi import FastAPI, Request
from opentelemetry.trace import Span, SpanKind, StatusCode
from opentelemetry.trace.propagation.tracecontext import TraceContextTextMapPropagator
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.db_tracing import db_tracer
from app.lab_profiles import METRIC_PROFILES
from app.tracing import create_tracer_provider


PROFILE_BY_EMAIL = {p["email"]: uid for uid, p in METRIC_PROFILES.items()}
TRACE_CONTEXT = TraceContextTextMapPropagator()


@asynccontextmanager
async def tracing_lifespan(app: FastAPI):
    """Un fournisseur par processus, arrêté proprement avec l'API."""
    provider = create_tracer_provider()
    try:
        app.state.tracer = provider.get_tracer("smartlife.api")
        yield
    finally:
        await run_in_threadpool(provider.shutdown)


def add_demo_attributes(span: Span, request: Request, route: str) -> None:
    """Reconstruire les exemples depuis les 200 profils autorisés."""
    uid = str(request.path_params.get("user_id", ""))
    query = {}
    if route == "/users":
        uid = PROFILE_BY_EMAIL.get(request.query_params.get("email", ""), "")
        if uid:
            query["email"] = METRIC_PROFILES[uid]["email"]
    elif route == "/activities":
        if request.method == "GET":
            uid = request.query_params.get("user_id", "")
            if uid in METRIC_PROFILES:
                query["user_id"] = uid
        elif request.method == "POST":
            uid = str(getattr(request.state, "sync_user_id", ""))

    if uid not in METRIC_PROFILES:
        return
    span.set_attribute("user.id", uid)
    if query:
        # URL de démonstration du TP4, sans recopier l'URL de la requête.
        span.set_attribute("url.full", f"http://smartlife.test{route}?{urlencode(query)}")


class TraceRequests:
    """Créer un span serveur autour de chaque requête métier."""

    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send):
        if scope["type"] != "http" or scope["path"] in ("/health", "/metrics"):
            return await self.app(scope, receive, send)

        request = Request(scope)
        method = request.method
        if method not in {"GET", "POST", "PUT", "DELETE", "PATCH", "HEAD", "OPTIONS"}:
            method = "_OTHER"

        # Seul le contexte technique est propagé, sans propager le baggage ni les en-têtes métier.
        context = TRACE_CONTEXT.extract({
            "traceparent": request.headers.get("traceparent", "")
        })
        tracer = request.app.state.tracer
        with tracer.start_as_current_span(
            method,
            context=context,
            kind=SpanKind.SERVER,
            record_exception=False,
            set_status_on_exception=False,
        ) as span:
            span.set_attribute("http.request.method", method)
            trace_id = f"{span.get_span_context().trace_id:032x}"

            async def send_traced(message: Message):
                if message["type"] == "http.response.start":
                    code = message["status"]
                    span.set_attribute("http.response.status_code", code)
                    if code >= 500:
                        span.set_status(StatusCode.ERROR)
                    MutableHeaders(scope=message)["X-Trace-ID"] = trace_id
                    route = getattr(scope.get("route"), "path", None)
                    if route:
                        span.update_name(f"{method} {route}")
                        span.set_attribute("http.route", route)
                        if 200 <= code < 300:
                            add_demo_attributes(span, request, route)
                await send(message)

            token = db_tracer.set(tracer)
            try:
                await self.app(scope, receive, send_traced)
            except Exception:
                # Ne pas enregistrer le contenu potentiellement sensible de l'erreur.
                span.set_status(StatusCode.ERROR)
                span.set_attribute("error.type", "application_error")
                raise
            finally:
                db_tracer.reset(token)
