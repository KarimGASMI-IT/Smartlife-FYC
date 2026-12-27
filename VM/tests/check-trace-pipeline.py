"""Tester l'export OTLP de l'image SmartLife vers Tempo via le Collector."""

import json
import time
from urllib.error import URLError
from urllib.request import ProxyHandler, Request, build_opener
from uuid import uuid4

from app.tracing import create_tracer_provider


TEMPO = "http://tempo:3200"
COLLECTOR = "http://otel-collector:13133"
client = build_opener(ProxyHandler({}))


def wait_for(url, label, check, timeout=60):
    """Tolérer le démarrage des services et l'envoi des traces par lots."""
    deadline = time.monotonic() + timeout
    last = "aucune réponse"
    while time.monotonic() < deadline:
        try:
            request = Request(url, headers={"Accept": "application/json"})
            with client.open(request, timeout=3) as response:
                if response.status == 200 and check(response.read()):
                    print(f"{label} : OK", flush=True)
                    return
                last = f"HTTP {response.status}, résultat attendu absent"
        except (URLError, OSError, ValueError) as error:
            last = str(error)
        time.sleep(2)
    raise SystemExit(f"Échec du contrôle {label} ({url}) après {timeout} s — {last}")


def main():
    wait_for(f"{TEMPO}/ready", "Tempo", lambda body: True)
    wait_for(f"{COLLECTOR}/", "Collector", lambda body: True)

    marker = uuid4().hex
    provider = create_tracer_provider()
    try:
        tracer = provider.get_tracer("smartlife.probe")
        with tracer.start_as_current_span("smartlife.pipeline.check") as span:
            if not span.is_recording():
                raise SystemExit("La trace de contrôle n'est pas échantillonnée.")
            span.set_attribute("smartlife.probe.id", marker)
            trace_id = f"{span.get_span_context().trace_id:032x}"
        print(f"Trace ID : {trace_id}", flush=True)
        if not provider.force_flush(timeout_millis=15000):
            raise SystemExit("Délai dépassé lors de l'envoi OTLP.")
    finally:
        provider.shutdown()

    def matches(body):
        data = json.dumps(json.loads(body))
        return marker in data and "smartlife.pipeline.check" in data

    wait_for(f"{TEMPO}/api/traces/{trace_id}", "Trace retrouvée dans Tempo", matches)
    print("PIPELINE SMARTLIFE : OK")


if __name__ == "__main__":
    main()
