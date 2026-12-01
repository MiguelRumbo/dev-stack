#!/usr/bin/env python3
"""Imports cruzados entre módulos: un módulo solo puede importar el contrato de otro.

Recorre <modulos>/<m>/** (JS, TS, Python) y reporta cada import que entra en las tripas de
otro módulo (todo lo que no sea su archivo o carpeta `contract`). El kernel y las
dependencias externas siempre están permitidos. Solo stdlib, Python 3.8+.

Uso:
  python3 check_imports.py                         # src/modules desde la carpeta actual
  python3 check_imports.py --modulos app/modules --contrato contract --json
Sale con 1 si hay imports cruzados, 2 si no existe la carpeta de módulos.
"""
import argparse
import json
import os
import re
import sys

EXT_JS = (".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".vue", ".svelte")
EXT_PY = (".py",)
JS = [re.compile(p) for p in (
    r"""\b(?:import|export)\b[^'"`;]*?\bfrom\s*['"]([^'"]+)['"]""",
    r"""\bimport\s*['"]([^'"]+)['"]""",
    r"""\brequire\(\s*['"]([^'"]+)['"]\s*\)""",
    r"""\bimport\(\s*['"]([^'"]+)['"]\s*\)""",
)]
PY_FROM = re.compile(r"^\s*from\s+(\.*[\w\.]*)\s+import\b")
PY_IMPORT = re.compile(r"^\s*import\s+([\w\.]+(?:\s*,\s*[\w\.]+)*)")


def partes(path):
    return [p for p in path.replace("\\", "/").split("/") if p and p != "."]


def destino_relativo(archivo, spec, raiz_mod):
    """Ruta normalizada (relativa a raiz_mod) de un import relativo, o None si sale de ahí."""
    base = os.path.dirname(archivo)
    destino = os.path.normpath(os.path.join(base, spec))
    rel = os.path.relpath(destino, raiz_mod)
    return None if rel.startswith("..") else partes(rel)


def destino_por_segmento(spec, nombre_mod):
    """`@/modules/pagos/x`, `src/modules/pagos`, `app.modules.pagos.x` → ['pagos', 'x']."""
    segs = partes(spec.replace(".", "/") if "/" not in spec else spec)
    if nombre_mod in segs:
        i = segs.index(nombre_mod)
        return segs[i + 1:] or None
    return None


def es_contrato(resto, contrato):
    if not resto:
        return False  # importar la carpeta del módulo entra por su index: no es el contrato
    primero = resto[0]
    return primero == contrato or primero.startswith(contrato + ".")


def imports_js(texto):
    for n, linea in enumerate(texto.splitlines(), 1):
        for rx in JS:
            for m in rx.finditer(linea):
                yield n, m.group(1)


def imports_py(texto, archivo, raiz_mod):
    for n, linea in enumerate(texto.splitlines(), 1):
        m = PY_FROM.match(linea)
        if m:
            spec = m.group(1)
            puntos = len(spec) - len(spec.lstrip("."))
            if puntos:
                base = os.path.dirname(archivo)
                for _ in range(puntos - 1):
                    base = os.path.dirname(base)
                resto = spec.lstrip(".").replace(".", "/")
                yield n, ("rel", os.path.join(base, resto) if resto else base)
            else:
                yield n, ("abs", spec)
            continue
        m = PY_IMPORT.match(linea)
        if m:
            for spec in m.group(1).split(","):
                yield n, ("abs", spec.strip())


def revisar(raiz, modulos, contrato):
    raiz_mod = os.path.abspath(os.path.join(raiz, modulos))
    if not os.path.isdir(raiz_mod):
        return None
    nombre_mod = os.path.basename(raiz_mod)
    hallazgos = []
    for mod in sorted(os.listdir(raiz_mod)):
        carpeta = os.path.join(raiz_mod, mod)
        if not os.path.isdir(carpeta):
            continue
        for dirpath, dirnames, files in os.walk(carpeta):
            dirnames[:] = [d for d in dirnames if d not in ("node_modules", "__pycache__", ".git", "dist", "build")]
            for nombre in sorted(files):
                archivo = os.path.join(dirpath, nombre)
                if not nombre.endswith(EXT_JS + EXT_PY):
                    continue
                try:
                    with open(archivo, encoding="utf-8", errors="replace") as f:
                        texto = f.read()
                except OSError:
                    continue
                if nombre.endswith(EXT_PY):
                    specs = []
                    for n, (tipo, spec) in imports_py(texto, archivo, raiz_mod):
                        if tipo == "rel":
                            rel = os.path.relpath(os.path.normpath(spec), raiz_mod)
                            specs.append((n, spec, None if rel.startswith("..") else partes(rel)))
                        else:
                            specs.append((n, spec, destino_por_segmento(spec, nombre_mod)))
                else:
                    specs = []
                    for n, spec in imports_js(texto):
                        if spec.startswith("."):
                            specs.append((n, spec, destino_relativo(archivo, spec, raiz_mod)))
                        else:
                            specs.append((n, spec, destino_por_segmento(spec, nombre_mod)))
                for n, spec, destino in specs:
                    if not destino or destino[0] == mod:
                        continue
                    if es_contrato(destino[1:], contrato):
                        continue
                    hallazgos.append({
                        "archivo": os.path.relpath(archivo, raiz).replace("\\", "/"), "linea": n,
                        "modulo": mod, "importa_de": destino[0], "import": spec,
                    })
    return hallazgos


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--raiz", default=".")
    ap.add_argument("--modulos", default="src/modules")
    ap.add_argument("--contrato", default="contract")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    hallazgos = revisar(args.raiz, args.modulos, args.contrato)
    if hallazgos is None:
        print(f"No existe {args.modulos}: nada que revisar (¿arquitectura plana?).")
        return 2
    if args.json:
        print(json.dumps(hallazgos, ensure_ascii=False, indent=2))
    elif hallazgos:
        for h in hallazgos:
            print(f"{h['archivo']}:{h['linea']}: {h['modulo']} importa tripas de {h['importa_de']} ({h['import']})")
        print(f"{len(hallazgos)} import(s) cruzado(s). Usa el contrato de cada módulo o un evento del kernel.")
    else:
        print("Sin imports cruzados.")
    return 1 if hallazgos else 0


if __name__ == "__main__":
    sys.exit(main())
