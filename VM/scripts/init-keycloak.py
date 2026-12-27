#!/usr/bin/env python3
"""Initialiser le mot de passe temporaire du compte administrateur du LAB."""
import argparse
import fcntl
import os
from pathlib import Path
import re
import secrets
import stat
import subprocess
import sys

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--show", action="store_true", help="Afficher localement le secret initial.")
args = parser.parse_args()
os.chdir(Path(__file__).resolve().parents[1])
p = Path(".env")
if not p.is_file() or p.is_symlink() or stat.S_IMODE(p.stat().st_mode) != 0o600:
    sys.exit("Fichier .env local en mode 600 requis après init-env.sh.")
if subprocess.run(["git", "check-ignore", "-q", "--", ".env"]).returncode:
    sys.exit("Le fichier .env doit être ignoré par Git.")

key = "KEYCLOAK_ADMIN_PASSWORD"
with p.open("r+", encoding="utf-8") as f:
    fcntl.flock(f, fcntl.LOCK_EX)
    content = f.read()
    rows = [s for s in content.splitlines() if re.match(r"^\s*(?:export\s+)?" + key + r"\b", s)]
    if not rows:
        if args.show:
            sys.exit("Secret absent.")
        f.seek(0, os.SEEK_END)
        if content and not content.endswith("\n"):
            f.write("\n")
        f.write(key + "=" + secrets.token_hex(24) + "\n")
        print("OK  Secret initial ajouté dans .env")
    elif len(rows) != 1 or not re.fullmatch(key + "=[0-9a-f]{48}", rows[0]):
        sys.exit("La variable Keycloak existe déjà dans un autre format. Aucun remplacement.")
    elif args.show:
        if not sys.stdout.isatty():
            sys.exit("Affichage réservé à un terminal interactif.")
        print(rows[0].split("=", 1)[1])
    else:
        print("OK  Secret initial conservé")
