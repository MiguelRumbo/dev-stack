#!/usr/bin/env python3
"""Copia las plantillas de metodo a un proyecto y rellena los marcadores {{...}}.

Nunca sobrescribe: lo que ya existe se reporta y se deja igual (la skill decide si propone
añadir una sección). Solo stdlib, Python 3.8+.

Uso (desde la raíz del proyecto):
  python3 scaffold.py --proyecto "Mi app" --proposito "Qué hace" \
      --arquitectura "modular por contratos (ver docs/arquitectura.md)" \
      --comentarios minimos --detalle-bitacora normal --main-directo "nunca" [--gemini]
  añade --dry-run para ver qué haría sin escribir nada.
"""
import argparse
import datetime
import os
import re
import subprocess
import sys

PLUGIN = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
TEMPLATES = os.path.join(PLUGIN, "templates")
# plantilla (relativa a templates/) -> destino (relativo al proyecto)
MAPA = [
    ("AGENTS.md", "AGENTS.md"),
    ("CLAUDE.md", "CLAUDE.md"),
    ("docs/README.md", "docs/README.md"),
    ("docs/arquitectura.md", "docs/arquitectura.md"),
    ("docs/BITACORA.md", "docs/BITACORA.md"),
    ("docs/LECCIONES.md", "docs/LECCIONES.md"),
    ("docs/seguridad.md", "docs/seguridad.md"),
    ("docs/adr/0000-plantilla.md", "docs/adr/0000-plantilla.md"),
    ("docs/adr/0001-adoptar-stack.md", "docs/adr/0001-adoptar-stack.md"),
    ("docs/modulos/_plantilla.md", "docs/modulos/_plantilla.md"),
    ("metodo/uso.json", ".metodo/uso.json"),
]
GEMINI = ("GEMINI.md", "GEMINI.md")
GITIGNORE = [".env*", "!.env.example", "*.local", "*.pem", "*.key"]
MARCADOR = re.compile(r"\{\{[A-Z_]+\}\}")


def usuario_git():
    try:
        r = subprocess.run(["git", "config", "user.name"], capture_output=True, text=True)
        return r.stdout.strip()
    except OSError:
        return ""


def rellenar(texto, valores):
    for k, v in valores.items():
        texto = texto.replace("{{" + k + "}}", v)
    return texto


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--destino", default=".")
    ap.add_argument("--proyecto", required=True)
    ap.add_argument("--proposito", required=True)
    ap.add_argument("--usuario", default="")
    ap.add_argument("--fecha", default=datetime.date.today().isoformat())
    ap.add_argument("--arquitectura", default="carpeta plana; proyecto pequeño")
    ap.add_argument("--comentarios", default="minimos", choices=["sin-comentarios", "minimos", "completos"])
    ap.add_argument("--detalle-bitacora", default="normal", choices=["breve", "normal", "detallado"])
    ap.add_argument("--main-directo", default="nunca")
    ap.add_argument("--gemini", action="store_true", help="crear también GEMINI.md")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args(argv)

    usuario = args.usuario or usuario_git()
    if not usuario:
        print("Falta el nombre para [quién]: pásalo con --usuario (git config user.name está vacío).")
        return 2
    valores = {
        "PROYECTO": args.proyecto, "PROPOSITO": args.proposito, "FECHA": args.fecha,
        "USUARIO": usuario, "ARQUITECTURA": args.arquitectura, "COMENTARIOS": args.comentarios,
        "DETALLE_BITACORA": args.detalle_bitacora, "MAIN_DIRECTO": args.main_directo,
    }
    destino = os.path.abspath(args.destino)
    creados, existentes, pendientes = [], [], []
    for origen, dest in MAPA + ([GEMINI] if args.gemini else []):
        src = os.path.join(TEMPLATES, origen)
        out = os.path.join(destino, dest)
        if not os.path.exists(src):
            print(f"FALTA la plantilla {origen} en {TEMPLATES}")
            return 1
        if os.path.exists(out):
            existentes.append(dest)
            continue
        with open(src, encoding="utf-8") as f:
            texto = rellenar(f.read(), valores)
        quedan = sorted(set(MARCADOR.findall(texto)))
        if quedan:
            pendientes.append(f"{dest}: {', '.join(quedan)}")
        if not args.dry_run:
            os.makedirs(os.path.dirname(out), exist_ok=True)
            with open(out, "w", encoding="utf-8", newline="\n") as f:
                f.write(texto)
        creados.append(dest)

    gitkeep = os.path.join(destino, "docs", "planes", ".gitkeep")
    if not os.path.exists(gitkeep):
        if not args.dry_run:
            os.makedirs(os.path.dirname(gitkeep), exist_ok=True)
            open(gitkeep, "w").close()
        creados.append("docs/planes/.gitkeep")

    gi = os.path.join(destino, ".gitignore")
    if os.path.exists(gi):
        with open(gi, encoding="utf-8", errors="replace") as f:
            actuales = {l.strip() for l in f}
        faltan = [e for e in GITIGNORE if e not in actuales]
        if faltan:
            print(f".gitignore existe; le faltan (proponer al usuario): {' '.join(faltan)}")
    else:
        if not args.dry_run:
            with open(gi, "w", encoding="utf-8", newline="\n") as f:
                f.write("# Secretos y archivos locales (dev-stack). Añade lo propio del stack técnico.\n")
                f.write("\n".join(GITIGNORE) + "\n")
        creados.append(".gitignore (mínimo: añade lo del lenguaje)")

    pref = "(dry-run) " if args.dry_run else ""
    for c in creados:
        print(f"{pref}creado   {c}")
    for e in existentes:
        print(f"{pref}existe   {e}  (no se tocó)")
    for p in pendientes:
        print(f"{pref}AVISO    marcadores sin rellenar en {p}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
