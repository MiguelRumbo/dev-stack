#!/usr/bin/env python3
"""Añade al final de docs/BITACORA.md el esqueleto de una entrada en el nivel elegido.

El nivel por defecto sale de la línea "Detalle de bitácora:" de AGENTS.md (o CLAUDE.md); si
no está, `normal`. Las plantillas viven en ../references/plantillas-bitacora.md. Solo
añade al final: la bitácora es append-only. Solo stdlib, Python 3.8+.

Uso: python3 entrada.py --tema "tarifas de envío" [--nivel breve|normal|detallado] [--imprimir]
"""
import argparse
import datetime
import os
import re
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
PLANTILLAS = os.path.join(AQUI, "..", "references", "plantillas-bitacora.md")
NIVELES = ("breve", "normal", "detallado")


def plantilla(nivel):
    with open(PLANTILLAS, encoding="utf-8") as f:
        texto = f.read()
    m = re.search(rf"<!-- plantilla:{nivel} -->\n(.*?)<!-- /plantilla:{nivel} -->", texto, re.S)
    if not m:
        raise SystemExit(f"No encontré la plantilla '{nivel}' en {PLANTILLAS}")
    return "\n".join(l for l in m.group(1).splitlines() if not l.startswith("```")).strip() + "\n"


def nivel_del_proyecto(raiz="."):
    for nombre in ("AGENTS.md", "CLAUDE.md"):
        try:
            with open(os.path.join(raiz, nombre), encoding="utf-8") as f:
                for linea in f:
                    if re.search(r"detalle de bit", linea, re.I):
                        m = re.search(r"\b(breve|normal|detallado)\b", linea)
                        if m:
                            return m.group(1)
        except OSError:
            continue
    return "normal"


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--tema", required=True)
    ap.add_argument("--nivel", choices=NIVELES)
    ap.add_argument("--fecha", default=datetime.date.today().isoformat())
    ap.add_argument("--archivo", default="docs/BITACORA.md")
    ap.add_argument("--imprimir", action="store_true", help="solo mostrar, no escribir")
    args = ap.parse_args(argv)
    nivel = args.nivel or nivel_del_proyecto(os.path.dirname(os.path.dirname(os.path.abspath(args.archivo))))
    texto = plantilla(nivel).replace("{{FECHA}}", args.fecha).replace("{{TEMA}}", args.tema)
    if args.imprimir:
        print(texto, end="")
        return 0
    if not os.path.exists(args.archivo):
        print(f"No existe {args.archivo}: corre primero /metodo:init.")
        return 1
    with open(args.archivo, encoding="utf-8") as f:
        actual = f.read()
    sep = "" if actual.endswith("\n\n") else ("\n" if actual.endswith("\n") else "\n\n")
    with open(args.archivo, "a", encoding="utf-8", newline="\n") as f:
        f.write(sep + texto)
    print(f"Entrada '{nivel}' añadida al final de {args.archivo}: rellena los <…> y borra lo que no aplique.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
