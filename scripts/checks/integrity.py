#!/usr/bin/env python3
"""Procedencia de los sha fijados: cada uno debe estar en la historia del repo original.

GitHub sirve por la URL del repo original cualquier commit de sus forks ("impostor commit"):
un sha que apunta a `owner/repo` puede ser código de un tercero que nunca pasó por ese repo.
Para cada plugin de terceros (marketplace.json) y cada repo vendorizado (vendored.lock) este
script clona sin blobs y comprueba que el sha sea alcanzable desde una rama o un tag de
upstream, y si es de la rama por defecto.

Nunca pide el sha directamente al remoto (un clon parcial lo traería del fork): solo mira si
aparece en `git rev-list --all` del clon. Solo stdlib; necesita red y git.

Uso: python scripts/checks/integrity.py [--solo nombre] [--json]
Sale con 1 si algún sha no está en la historia de upstream.
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ENV = dict(os.environ, GIT_NO_LAZY_FETCH="1", GIT_TERMINAL_PROMPT="0")


def git(*args, cwd=None, check=True):
    return subprocess.run(["git", *args], cwd=cwd, check=check, capture_output=True, text=True,
                          encoding="utf-8", errors="replace", env=ENV)


def objetivos():
    market = json.loads((ROOT / ".claude-plugin" / "marketplace.json").read_text(encoding="utf-8"))
    for p in market["plugins"]:
        src = p["source"]
        if isinstance(src, dict) and src.get("source") in ("github", "git-subdir", "url"):
            spec = src.get("repo") or src.get("url")
            yield p["name"], spec, src.get("sha", "")
    lock = ROOT / "scripts" / "vendored.lock"
    if lock.exists():
        for linea in lock.read_text(encoding="utf-8").splitlines():
            linea = linea.strip()
            if linea and not linea.startswith("#"):
                repo, sha = linea.split()
                yield f"{repo} (vendorizado)", repo, sha


def url_de(spec):
    return spec if "://" in spec else f"https://github.com/{spec}"


def procedencia(clon, sha):
    """'rama-por-defecto' | 'otra-rama-o-tag' | 'fuera-de-la-historia'. `clon` es un clon de
    upstream con sus ramas y tags (bare o no). No toca objetos que no estén ya en el clon."""
    alcanzables = set(git("rev-list", "--all", cwd=clon).stdout.split())
    if sha not in alcanzables:
        return "fuera-de-la-historia"
    head = git("rev-parse", "HEAD", cwd=clon).stdout.strip()
    r = git("merge-base", "--is-ancestor", sha, head, cwd=clon, check=False)
    return "rama-por-defecto" if r.returncode == 0 else "otra-rama-o-tag"


def revisar(nombre, spec, sha):
    if not sha:
        return {"nombre": nombre, "repo": spec, "sha": sha, "estado": "sin-sha"}
    with tempfile.TemporaryDirectory() as tmp:
        r = git("clone", "-q", "--bare", "--filter=blob:none", url_de(spec), tmp, check=False)
        if r.returncode != 0:
            return {"nombre": nombre, "repo": spec, "sha": sha, "estado": "error", "detalle": r.stderr.strip()[:200]}
        return {"nombre": nombre, "repo": spec, "sha": sha, "estado": procedencia(tmp, sha)}


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--solo", help="nombre de plugin o repo")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    resultados = [revisar(n, s, sha) for n, s, sha in objetivos()
                  if args.solo is None or args.solo in (n, s, n.split(" ")[0])]
    if args.json:
        print(json.dumps(resultados, ensure_ascii=False, indent=2))
    else:
        icono = {"rama-por-defecto": "ok   ", "otra-rama-o-tag": "AVISO", "fuera-de-la-historia": "ERROR",
                 "sin-sha": "ERROR", "error": "ERROR"}
        for r in resultados:
            extra = f"  {r.get('detalle', '')}" if r.get("detalle") else ""
            print(f"{icono[r['estado']]}  {r['nombre']:30} {r['sha'][:12]:12} {r['estado']}{extra}")
        malos = [r for r in resultados if icono[r["estado"]] == "ERROR"]
        print(f"integrity.py: {len(resultados)} fijación(es), {len(malos)} fuera de la historia de upstream o con error")
    return 1 if any(r["estado"] in ("fuera-de-la-historia", "sin-sha", "error") for r in resultados) else 0


if __name__ == "__main__":
    sys.exit(main())
