#!/usr/bin/env python3
"""Ajouter le mot de passe initial de Grafana dans le fichier .env local de la VM."""
import os
from pathlib import Path
import re
import secrets
import stat
import subprocess

os.chdir(Path(__file__).resolve().parents[1])
env = Path(".env")
if env.is_symlink() or not env.is_file() or stat.S_IMODE(env.stat().st_mode) != 0o600:
    raise SystemExit("Fichier .env local attendu en mode 600 après init-env.sh.")
if subprocess.run(["git", "check-ignore", "-q", "--", ".env"]).returncode:
    raise SystemExit("Arrêt. Le fichier .env doit être ignoré par Git.")
with env.open("a+", encoding="utf-8") as file:
    import fcntl
    fcntl.flock(file, fcntl.LOCK_EX)
    file.seek(0)
    data = file.read()
    lines = [s for s in data.splitlines()
             if re.match(r"^\s*(?:export\s+)?GRAFANA_ADMIN_PASSWORD\b", s)]
    if not lines:
        if data and not data.endswith("\n"):
            file.write("\n")
        file.write("GRAFANA_ADMIN_PASSWORD=" + secrets.token_hex(24) + "\n")
        print("Mot de passe Grafana généré dans .env.")
    elif len(lines) == 1 and re.fullmatch(r"GRAFANA_ADMIN_PASSWORD=[0-9a-f]{48}", lines[0]):
        print("Mot de passe Grafana existant conservé.")
    else:
        raise SystemExit("La variable Grafana existe déjà dans un autre format. Aucun remplacement.")
