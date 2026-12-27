#!/usr/bin/env python3
"""Recette SmartLife V0 via Grafana. Une lecture du profil synthétique, aucune écriture métier."""
import base64
import json
from pathlib import Path
import re
import time
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import build_opener, HTTPRedirectHandler, ProxyHandler, Request


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


client = build_opener(ProxyHandler({}), NoRedirect())
env = (Path(__file__).resolve().parents[1] / ".env").read_text()
passwords = re.findall(r"^GRAFANA_ADMIN_PASSWORD=([0-9a-f]{48})$", env, re.M)
if len(passwords) != 1:
    raise SystemExit("Vérifier la variable Grafana dans .env sans la publier.")
auth = base64.b64encode(("admin:" + passwords[0]).encode()).decode()


def get(path, **params):
    url = "http://127.0.0.1:3000" + path
    if params:
        url += "?" + urlencode(params)
    req = Request(url, headers={"Authorization": "Basic " + auth, "Accept": "application/json"})
    with client.open(req, timeout=6) as resp:
        return json.load(resp)


def wait_for(label, check, timeout=45):
    deadline = time.monotonic() + timeout
    while True:
        try:
            if check():
                print("OK  " + label, flush=True)
                return
            reason = "données attendues absentes"
        except HTTPError as exc:
            reason = "HTTP " + str(exc.code)
            if exc.code in (401, 403):
                raise SystemExit(label + " • " + reason + " • vérifier le compte local Grafana.")
        except (OSError, ValueError, KeyError, TypeError) as exc:
            reason = type(exc).__name__
        if time.monotonic() >= deadline:
            raise SystemExit("ÉCHEC  " + label + " • " + reason)
        time.sleep(2)


wait_for("Grafana et sa base interne", lambda: get("/api/health")["database"] == "ok", 100)
print("Version de Grafana", get("/api/health")["version"])
sources = {"prometheus": "http://prometheus:9090", "loki": "http://loki:3100",
           "tempo": "http://tempo:3200"}
for name, url in sources.items():
    def source_ok():
        info = get("/api/datasources/uid/sl-" + name)
        return info["type"] == name and info["url"].rstrip("/") == url
    wait_for("Source " + name, source_ok, 20)

for uid in ("smartlife-v0", "smartlife-cardinalite"):
    def dashboard_ok():
        item = get("/apis/dashboard.grafana.app/v1/namespaces/default/dashboards/" + uid)
        return item["metadata"]["name"] == uid and bool(item["spec"]["panels"])
    wait_for("Tableau de bord " + uid, dashboard_ok)

start = time.time_ns()
with client.open("http://127.0.0.1/api/users/4821", timeout=10) as response:
    trace = response.headers.get("X-Trace-ID", "")
    if json.load(response)["id"] != 4821 or not re.fullmatch(r"[a-f0-9]{32}", trace):
        raise SystemExit("ÉCHEC  Profil 4821 ou X-Trace-ID incorrect.")

proxy = "/api/datasources/proxy/uid/sl-"


def prometheus():
    path = "/apis/dashboard.grafana.app/v1/namespaces/default/dashboards/smartlife-v0"
    panels = get(path)["spec"]["panels"]
    panel, = [p for p in panels if p["title"] == "État de l’API"]
    expr = panel["targets"][0]["expr"]
    data = get(proxy + "prometheus/api/v1/query", query=expr)
    return [r["value"][1] for r in data["data"]["result"]] == ["1"]


def loki():
    data = get(proxy + "loki/loki/api/v1/query_range",
               query='{job="smartlife-api"} |= "user_id=4821"', start=start, limit=10)
    return any(row.get("values") for row in data["data"]["result"])


def tempo():
    data = get(proxy + "tempo/api/traces/" + trace)
    return "SELECT users" in json.dumps(data) and "GET /users/{user_id}" in json.dumps(data)


wait_for("Prometheus via Grafana • cible API disponible", prometheus)
wait_for("Loki via Grafana • nouveau journal du profil 4821", loki)
wait_for("Tempo via Grafana • trace HTTP et SQL " + trace, tempo, 60)
print("RECETTE GRAFANA V0 : OK")
