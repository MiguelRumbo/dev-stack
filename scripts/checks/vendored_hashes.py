#!/usr/bin/env python3
"""Hashes de las copias vendorizadas contra su origen. Solo stdlib.

scripts/vendored.sha256 guarda, por cada archivo vendorizado, su sha256, la ruta local y de
qué archivo del repo original sale. Así:

  sin argumentos  comprueba (sin red) que cada archivo vendorizado sigue igual que en el
                  manifiesto y que no sobra ni falta ninguno: un cambio a mano en una copia
                  de terceros, o un archivo colado en un PR, falla aquí.
  --upstream      además baja cada repo en el sha de scripts/vendored.lock y compara el
                  sha256 de cada archivo con el del original (necesita red y git).
  --escribir      regenera el manifiesto (lo llama sync-vendored.sh después de copiar).

Uso: python scripts/checks/vendored_hashes.py [--upstream | --escribir]
"""
import argparse
import hashlib
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MANIFIESTO = ROOT / "scripts" / "vendored.sha256"
LOCK = ROOT / "scripts" / "vendored.lock"
# (repo, ruta en upstream, ruta en este repo). Una ruta que termina en / es una carpeta: lo de
# dentro se mapea 1:1. Debe coincidir con lo que copia scripts/sync-vendored.sh.
MAPA = [
    ("anthropics/skills", "skills/frontend-design/", "plugins/frontend-design/skills/frontend-design/"),
    ("anthropics/skills", "skills/frontend-design/LICENSE.txt", "plugins/frontend-design/LICENSE"),
    ("emilkowalski/skill", "skills/", "plugins/emil-design-eng/skills/"),
    ("emilkowalski/skill", "LICENSE", "plugins/emil-design-eng/LICENSE"),
    ("affaan-m/ecc", "agents/", "plugins/ecc-agents/agents/"),
    ("affaan-m/ecc", "LICENSE", "plugins/ecc-agents/LICENSE"),
]


def sha256(datos):
    return hashlib.sha256(datos).hexdigest()


def locales():
    """{ruta local: (repo, ruta upstream)} de todo lo vendorizado que hay en disco."""
    out = {}
    for repo, up, local in MAPA:
        if local.endswith("/"):
            base = ROOT / local
            for f in sorted(base.rglob("*")) if base.exists() else []:
                if f.is_file() and "__pycache__" not in f.parts:
                    rel = f.relative_to(base).as_posix()
                    out[local + rel] = (repo, up + rel)
        elif (ROOT / local).exists():
            out[local] = (repo, up)
    return out


def leer_manifiesto():
    out = {}
    if not MANIFIESTO.exists():
        return out
    for linea in MANIFIESTO.read_text(encoding="utf-8").splitlines():
        if not linea.strip() or linea.startswith("#"):
            continue
        digest, local, origen = linea.split("  ", 2)
        repo, up = origen.split(":", 1)
        out[local] = (digest, repo, up)
    return out


def escribir():
    lineas = ["# sha256  ruta local  repo:ruta upstream   (lo escribe scripts/checks/vendored_hashes.py --escribir)"]
    for local, (repo, up) in sorted(locales().items()):
        lineas.append(f"{sha256((ROOT / local).read_bytes())}  {local}  {repo}:{up}")
    MANIFIESTO.write_text("\n".join(lineas) + "\n", encoding="utf-8", newline="\n")
    print(f"vendored_hashes.py: {len(lineas) - 1} archivo(s) en {MANIFIESTO.relative_to(ROOT).as_posix()}")
    return 0


def comprobar():
    errores = []
    manifiesto, actuales = leer_manifiesto(), locales()
    if not manifiesto:
        errores.append("falta scripts/vendored.sha256: corre bash scripts/sync-vendored.sh")
    for local in sorted(set(actuales) - set(manifiesto)):
        errores.append(f"{local}: archivo vendorizado que no está en el manifiesto (¿añadido a mano?)")
    for local in sorted(set(manifiesto) - set(actuales)):
        errores.append(f"{local}: está en el manifiesto pero no en disco")
    for local in sorted(set(manifiesto) & set(actuales)):
        if sha256((ROOT / local).read_bytes()) != manifiesto[local][0]:
            errores.append(f"{local}: no coincide con su hash (una copia de terceros no se edita a mano)")
    return errores, manifiesto


def upstream(manifiesto):
    pins = {}
    for linea in LOCK.read_text(encoding="utf-8").splitlines():
        linea = linea.strip()
        if linea and not linea.startswith("#"):
            repo, sha = linea.split()
            pins[repo.lower()] = (repo, sha)
    errores = []
    por_repo = {}
    for local, (digest, repo, up) in manifiesto.items():
        por_repo.setdefault(repo.lower(), []).append((local, digest, up))
    for clave, archivos in sorted(por_repo.items()):
        repo, sha = pins.get(clave, (clave, None))
        if not sha:
            errores.append(f"{repo}: no está en scripts/vendored.lock")
            continue
        with tempfile.TemporaryDirectory() as tmp:
            for cmd in (["init", "-q"], ["fetch", "-q", "--depth=1", f"https://github.com/{repo}", sha]):
                r = subprocess.run(["git", *cmd], cwd=tmp, capture_output=True, text=True)
                if r.returncode != 0:
                    errores.append(f"{repo}@{sha[:12]}: no se pudo bajar ({r.stderr.strip()[:160]})")
                    break
            else:
                for local, digest, up in archivos:
                    r = subprocess.run(["git", "cat-file", "blob", f"{sha}:{up}"], cwd=tmp, capture_output=True)
                    if r.returncode != 0:
                        errores.append(f"{local}: {repo}@{sha[:12]} no tiene {up}")
                    elif sha256(r.stdout) != digest:
                        errores.append(f"{local}: distinto de {repo}@{sha[:12]}:{up}")
                print(f"  {repo}@{sha[:12]}: {len(archivos)} archivo(s) comparados")
    return errores


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--escribir", action="store_true")
    ap.add_argument("--upstream", action="store_true")
    args = ap.parse_args(argv)
    if args.escribir:
        return escribir()
    errores, manifiesto = comprobar()
    if args.upstream and not errores:
        errores += upstream(manifiesto)
    for e in errores:
        print(f"ERROR  {e}")
    print(f"vendored_hashes.py: {len(manifiesto)} archivo(s), {len(errores)} error(es)"
          + (" · comparados con upstream" if args.upstream else ""))
    return 1 if errores else 0


if __name__ == "__main__":
    sys.exit(main())
