"""Spans PostgreSQL associés aux requêtes HTTP de SmartLife."""

import re
from contextvars import ContextVar

import psycopg
from opentelemetry.trace import SpanKind, StatusCode, Tracer, get_current_span

from app.lab_profiles import METRIC_PROFILES


# Le contexte FastAPI est aussi disponible dans les routes synchrones.
db_tracer: ContextVar[Tracer | None] = ContextVar("smartlife_db_tracer", default=None)
DEMO_EMAILS = {p["email"]: p["email"] for p in METRIC_PROFILES.values()}
DEMO_IDS = {int(uid): uid for uid in METRIC_PROFILES}


def describe_query(query, params):
    """Limiter les noms aux opérations connues et les exemples aux profils du TP4."""
    sql = " ".join(query.lower().split()) if isinstance(query, str) else ""
    operation = sql.partition(" ")[0].upper()
    if operation not in {"SELECT", "INSERT", "UPDATE", "DELETE"}:
        return "SQL", {"db.system.name": "postgresql"}

    attributes = {"db.system.name": "postgresql", "db.operation.name": operation}
    match = re.search(r"\b(?:from|into|update) (?:public\.)?(users|activity_events)\b", sql)
    if not match:
        return operation, attributes

    table = match.group(1)
    attributes["db.collection.name"] = table
    name = f"{operation} {table}"

    # Exemples synthétiques pour la minimisation au TP4. Ces chaînes ne sont
    # jamais exécutées. Ni le SQL brut ni les paramètres libres ne sont exportés.
    if operation == "SELECT" and isinstance(params, (tuple, list)) and params:
        first = params[0]
        example = None
        if table == "users" and type(first) is str and first in DEMO_EMAILS:
            example = f"SELECT id FROM users WHERE email = '{DEMO_EMAILS[first]}'"
        elif type(first) is int and first in DEMO_IDS:
            column = "user_id" if table == "activity_events" else "id"
            if re.search(rf"\b{column}\s*=\s*%s", sql):
                example = f"SELECT id FROM {table} WHERE {column} = '{DEMO_IDS[first]}'"

        if example:
            attributes["db.query.text"] = example
            attributes["smartlife.query.synthetic"] = True

    return name, attributes


class TracedCursor(psycopg.Cursor):
    """Mesurer execute() en conservant les paramètres et le curseur psycopg."""

    def execute(self, query, params=None, *, prepare=None, binary=None):
        tracer = db_tracer.get()
        if tracer is None or not get_current_span().is_recording():
            return super().execute(query, params, prepare=prepare, binary=binary)

        name, attributes = describe_query(query, params)
        with tracer.start_as_current_span(
            name,
            kind=SpanKind.CLIENT,
            attributes=attributes,
            record_exception=False,
            set_status_on_exception=False,
        ) as span:
            try:
                return super().execute(query, params, prepare=prepare, binary=binary)
            except Exception as exc:
                span.set_status(StatusCode.ERROR)
                span.set_attribute("error.type", type(exc).__name__)
                raise
