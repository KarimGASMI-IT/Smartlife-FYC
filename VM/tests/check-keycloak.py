#!/usr/bin/env python3
"""Contrôles en lecture seule de Keycloak pour la V0, sans jeton administrateur."""
import json
import os
from pathlib import Path
import subprocess
import sys
from urllib.request import build_opener, HTTPRedirectHandler, ProxyHandler, Request

os.chdir(Path(__file__).resolve().parents[1])
PUBLIC = "http://127.0.0.1:18081"
PATH = "/realms/master/.well-known/openid-configuration"


def check(ok, label):
    if not ok:
        sys.exit("ÉCHEC  " + label)
    print("OK  " + label, flush=True)


def output(*args):
    return subprocess.check_output(args, text=True, timeout=20).strip()


class LocalOnly(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


client = build_opener(ProxyHandler({}), LocalOnly())
container = output("docker", "compose", "ps", "-q", "keycloak")
check(bool(container), "Conteneur Keycloak présent")


def inspect(field):
    value = output("docker", "inspect", "--format", "{{json ." + field + "}}", container)
    return json.loads(value)


check(inspect("State.Health.Status") == "healthy", "Sonde interne /health/ready")
ports = {k: v for k, v in inspect("NetworkSettings.Ports").items() if v}
check(ports == {"8080/tcp": [{"HostIp": "127.0.0.1", "HostPort": "8080"}]},
      "Seul le port HTTP est publié sur 127.0.0.1:8080")
check(any(m["Type"] == "volume" and m["Destination"] == "/opt/keycloak/data" and m["RW"]
          for m in inspect("Mounts")), "Volume de données Keycloak monté en écriture")

try:
    req = Request("http://127.0.0.1:8080" + PATH, headers={"Host": "127.0.0.1:18081"})
    with client.open(req, timeout=10) as response:
        metadata = json.load(response)
    issuer = PUBLIC + "/realms/master"
    check(metadata.get("issuer") == issuer, "Émetteur OIDC " + issuer)
    check(metadata.get("authorization_endpoint") == issuer + "/protocol/openid-connect/auth",
          "Adresse d’autorisation adaptée au navigateur")
    req = Request("http://127.0.0.1:8080/admin/master/console/", headers={"Host": "127.0.0.1:18081"})
    with client.open(req, timeout=10) as response:
        check(response.status == 200 and response.headers.get_content_type() == "text/html",
              "Page de la console d’administration")
except (OSError, ValueError) as exc:
    sys.exit("Échec du contrôle HTTP local • " + str(exc))

probe = """
import json
from urllib.request import build_opener, ProxyHandler
client = build_opener(ProxyHandler({}))
with client.open('http://keycloak:8080' + %r, timeout=8) as response:
    print(json.load(response)['issuer'])
""" % PATH
check(output("docker", "compose", "exec", "-T", "api", "python", "-c", probe) == issuer,
      "Découverte OIDC accessible sur le réseau Docker")
print("RECETTE KEYCLOAK V0 : OK")
