"""Configuration des traces OpenTelemetry du laboratoire SmartLife."""

import os

from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import (
    BatchSpanProcessor,
    SpanExporter,
)
from opentelemetry.exporter.otlp.proto.http.trace_exporter import (
    OTLPSpanExporter,
)


SERVICE_NAME = "smartlife-api"
SERVICE_VERSION = "0.1.0"
ENVIRONMENT = "lab"

DEFAULT_TRACES_ENDPOINT = (
    "http://otel-collector:4318/v1/traces"
)


def create_tracer_provider(
    exporter: SpanExporter | None = None,
) -> TracerProvider:
    """Créer le fournisseur de traces de l'application."""

    resource = Resource.create(
        attributes={
            "service.name": SERVICE_NAME,
            "service.version": SERVICE_VERSION,
            "deployment.environment.name": ENVIRONMENT,
        }
    )

    provider = TracerProvider(resource=resource)

    # Export HTTP vers OpenTelemetry Collector sur le réseau Docker.
    if exporter is None:
        endpoint = os.getenv(
            "OTEL_EXPORTER_OTLP_TRACES_ENDPOINT",
            DEFAULT_TRACES_ENDPOINT,
        )

        exporter = OTLPSpanExporter(
            endpoint=endpoint,
            timeout=5,
        )

    # Transmission asynchrone des traces par lots.
    processor = BatchSpanProcessor(
        exporter,
        max_queue_size=2048,
        schedule_delay_millis=5000,
        max_export_batch_size=512,
    )

    provider.add_span_processor(processor)

    return provider
