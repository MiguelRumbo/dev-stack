#!/usr/bin/env python3
"""Lecciones aprendidas (docs/LECCIONES.md): resumen, nueva, retro y validar. Solo stdlib.

Uso (desde la raíz del proyecto):
  python3 lecciones.py resumen [--max 8]        # reglas de las lecciones activas
  python3 lecciones.py nueva --titulo "…" [--alcance proyecto|stack] [--modulo x] [--usuario x]
  python3 lecciones.py retro [--dias 90]        # candidatas a promover, registrar o cerrar
  python3 lecciones.py validar                  # formato e ids únicos (sale 1 si hay errores)
"""
import argparse
import datetime
import re
import sys

ENCABEZADO = re.compile(r"^## (L-(\d{4,}))\s*·\s*(.+?)\s*$")
CAMPO = re.compile(r"^- \*\*([^*]+):\*\*\s*(.*)$")
EN_LINEA = re.compile(r"\*\*([^*]+):\*\*\s*([^·]*)")
REQUERIDOS = ("Estado", "Fecha", "Qué pasó", "Causa", "Regla", "Cómo detectarlo")
ENTRADA = re.compile(r"^## (\d{4}-\d{2}-\d{2})\b(.*)$")


def leer(ruta):
    try:
        with open(ruta, encoding="utf-8") as f:
            # Los comentarios HTML (la plantilla trae ahí un ejemplo) no son lecciones.
            lineas = re.sub(r"<!--.*?-->", "", f.read(), flags=re.S).splitlines()
    except OSError:
        return []
    out, actual = [], None
    for n, linea in enumerate(lineas, 1):
        m = ENCABEZADO.match(linea)
        if m:
            actual = {"id": m.group(1), "num": int(m.group(2)), "titulo": m.group(3), "linea": n, "campos": {}}
            out.append(actual)
            continue
        if actual is None:
            continue
        if linea.startswith("## "):
            actual = None
            continue
        m = CAMPO.match(linea)
        if m:
            # Una línea puede traer varios campos: "**Fecha:** x · **Veces:** 1 · …"
            for k, v in EN_LINEA.findall(linea):
                actual["campos"][k.strip()] = v.strip()
    return out


def activa(l):
    return l["campos"].get("Estado", "").lower().startswith("activa")


def cmd_resumen(args):
    activas = [l for l in leer(args.archivo) if activa(l)]
    for l in activas[:args.max]:
        regla = l["campos"].get("Regla") or l["titulo"]
        print(f"{l['id']} · {regla}")
    if len(activas) > args.max:
        print(f"(+{len(activas) - args.max} más en {args.archivo})")
    return 0


def cmd_nueva(args):
    todas = leer(args.archivo)
    num = max([l["num"] for l in todas] + [0]) + 1
    hoy = datetime.date.today().isoformat()
    bloque = (
        f"\n## L-{num:04d} · {args.titulo}\n"
        f"- **Estado:** activa\n"
        f"- **Fecha:** {hoy} · **Veces:** 1 · **Alcance:** {args.alcance}"
        + (f" · **Módulo:** {args.modulo}" if args.modulo else "") + "\n"
        f"- **Qué pasó:** <síntoma observable, sin culpas>\n"
        f"- **Causa:** <causa raíz, no el síntoma>\n"
        f"- **Regla:** <qué hacer distinto, una línea en imperativo>\n"
        f"- **Cómo detectarlo:** <test, check de CI, grep o señal temprana>\n"
        f"- **Origen:** docs/BITACORA.md ({hoy}) · [{args.usuario or '<quién>'}]\n"
    )
    try:
        with open(args.archivo, encoding="utf-8") as f:
            actual = f.read()
    except OSError:
        print(f"No existe {args.archivo}: corre /metodo:init o crea el archivo desde la plantilla.")
        return 1
    with open(args.archivo, "a", encoding="utf-8", newline="\n") as f:
        f.write(("" if actual.endswith("\n") else "\n") + bloque)
    print(f"L-{num:04d} añadida a {args.archivo}: rellena los <…>.")
    return 0


def cmd_retro(args):
    todas = leer(args.archivo)
    hoy = datetime.date.today()
    hallazgos = []
    for l in todas:
        if not activa(l):
            continue
        c = l["campos"]
        try:
            veces = int(re.sub(r"\D", "", c.get("Veces", "1")) or 1)
        except ValueError:
            veces = 1
        alcance = c.get("Alcance", "proyecto").lower()
        if veces >= 2 and alcance.startswith("stack"):
            hallazgos.append(f"PROMOVER A STACK  {l['id']} ({veces} veces): {l['titulo']}")
        elif veces >= 2:
            hallazgos.append(f"PROMOVER         {l['id']} ({veces} veces): automatizar o pasar a AGENTS.md — {l['titulo']}")
        fecha = re.search(r"\d{4}-\d{2}-\d{2}", c.get("Fecha", ""))
        if fecha and veces == 1:
            edad = (hoy - datetime.date.fromisoformat(fecha.group(0))).days
            if edad > args.dias:
                hallazgos.append(f"¿SIGUE VIGENTE?  {l['id']} ({edad} días sin repetirse): {l['titulo']}")
    ids = {l["id"] for l in todas}
    try:
        with open(args.bitacora, encoding="utf-8") as f:
            bitacora = f.read().splitlines()
    except OSError:
        bitacora = []
    fecha_entrada = ""
    for linea in bitacora:
        m = ENTRADA.match(linea)
        if m:
            fecha_entrada = m.group(1)
            continue
        if linea.startswith("**Imprevistos:**"):
            texto = linea.split(":**", 1)[1].strip()
            if texto and texto not in ("—", "-", "ninguno", "Ninguno") and not (set(re.findall(r"L-\d{4,}", texto)) & ids):
                hallazgos.append(f"REGISTRAR        imprevisto del {fecha_entrada} sin lección: {texto[:120]}")
    for h in hallazgos:
        print(h)
    if not hallazgos:
        print("Sin candidatas. Nada que promover ni registrar.")
    return 0


def cmd_validar(args):
    todas = leer(args.archivo)
    errores, vistos = [], set()
    for l in todas:
        if l["id"] in vistos:
            errores.append(f"línea {l['linea']}: {l['id']} repetido")
        vistos.add(l["id"])
        for campo in REQUERIDOS:
            if not l["campos"].get(campo):
                errores.append(f"línea {l['linea']}: {l['id']} sin '{campo}'")
    for e in errores:
        print(f"ERROR  {e}")
    print(f"{len(todas)} lección(es), {len(errores)} error(es)")
    return 1 if errores else 0


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("comando", choices=["resumen", "nueva", "retro", "validar"])
    ap.add_argument("--archivo", default="docs/LECCIONES.md")
    ap.add_argument("--bitacora", default="docs/BITACORA.md")
    ap.add_argument("--max", type=int, default=8)
    ap.add_argument("--dias", type=int, default=90)
    ap.add_argument("--titulo")
    ap.add_argument("--alcance", default="proyecto", choices=["proyecto", "stack"])
    ap.add_argument("--modulo")
    ap.add_argument("--usuario")
    args = ap.parse_args(argv)
    if args.comando == "nueva" and not args.titulo:
        ap.error("nueva requiere --titulo")
    return {"resumen": cmd_resumen, "nueva": cmd_nueva, "retro": cmd_retro, "validar": cmd_validar}[args.comando](args)


if __name__ == "__main__":
    sys.exit(main())
