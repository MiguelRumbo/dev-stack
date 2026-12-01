#!/usr/bin/env python3
"""Archiva entradas viejas de docs/BITACORA.md por trimestre sin editar ninguna.

Una entrada empieza en `## AAAA-MM-DD`. Si la bitácora pasa de --limite líneas, las entradas
más viejas (todas menos las últimas --conservar) se mueven tal cual a
docs/bitacora/<año>-Q<n>.md, y BITACORA.md queda con su cabecera, las últimas entradas y un
índice "## Archivo histórico". Por defecto solo muestra qué haría; escribe con --aplicar.

Uso: python3 archivar_bitacora.py [--archivo docs/BITACORA.md] [--limite 2000] [--conservar 15] [--aplicar]
"""
import argparse
import os
import re
import sys

ENTRADA = re.compile(r"^## (\d{4})-(\d{2})-(\d{2})\b")
SECCION = re.compile(r"^## ")
INDICE = "## Archivo histórico"


def bloques(lineas):
    """[(tipo, fecha, [líneas])]: 'cabecera' antes del primer ##, 'entrada' o 'seccion'."""
    out, actual = [], ("cabecera", None, [])
    for linea in lineas:
        if SECCION.match(linea):
            out.append(actual)
            m = ENTRADA.match(linea)
            actual = ("entrada", m.groups() if m else None, [linea]) if m else ("seccion", linea.strip(), [linea])
        else:
            actual[2].append(linea)
    out.append(actual)
    return [b for b in out if b[2] or b[0] != "cabecera"]


def trimestre(fecha):
    anio, mes, _ = fecha
    return f"{anio}-Q{(int(mes) - 1) // 3 + 1}"


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--archivo", default="docs/BITACORA.md")
    ap.add_argument("--limite", type=int, default=2000)
    ap.add_argument("--conservar", type=int, default=15)
    ap.add_argument("--aplicar", action="store_true")
    args = ap.parse_args(argv)

    with open(args.archivo, encoding="utf-8") as f:
        lineas = f.read().splitlines(keepends=True)
    if len(lineas) <= args.limite:
        print(f"{args.archivo}: {len(lineas)} líneas (límite {args.limite}). Nada que archivar.")
        return 0
    bs = bloques(lineas)
    entradas = [i for i, b in enumerate(bs) if b[0] == "entrada"]
    viejas = entradas[:-args.conservar] if args.conservar else entradas
    if not viejas:
        print("Todas las entradas están dentro de las que se conservan. Nada que archivar.")
        return 0
    carpeta = os.path.join(os.path.dirname(args.archivo), "bitacora")
    por_trimestre = {}
    for i in viejas:
        por_trimestre.setdefault(trimestre(bs[i][1]), []).append(bs[i][2])

    resto = [b for i, b in enumerate(bs) if i not in set(viejas) and not (b[0] == "seccion" and b[1] == INDICE)]
    previos = sorted(n[:-3] for n in os.listdir(carpeta) if n.endswith(".md")) if os.path.isdir(carpeta) else []
    todos = sorted(set(previos) | set(por_trimestre))
    indice = [INDICE + "\n", "\n"] + [f"- [{t}](bitacora/{t}.md)\n" for t in todos] + ["\n"]

    nuevo = []
    for tipo, _, ls in resto:
        nuevo.extend(ls)
    if nuevo and not nuevo[-1].endswith("\n"):
        nuevo[-1] += "\n"
    nuevo.extend(["\n"] + indice)

    for t, ents in sorted(por_trimestre.items()):
        destino = os.path.join(carpeta, f"{t}.md")
        print(f"{'mover' if args.aplicar else '(dry-run) mover'} {len(ents)} entrada(s) → {destino}")
        if args.aplicar:
            os.makedirs(carpeta, exist_ok=True)
            nuevo_archivo = not os.path.exists(destino)
            with open(destino, "a", encoding="utf-8", newline="\n") as f:
                if nuevo_archivo:
                    f.write(f"# Bitácora archivada {t}\n\nEntradas movidas tal cual desde BITACORA.md.\n\n")
                for ls in ents:
                    f.write("".join(ls).rstrip("\n") + "\n\n")
    if args.aplicar:
        with open(args.archivo, "w", encoding="utf-8", newline="\n") as f:
            f.write("".join(nuevo))
        print(f"{args.archivo}: {len(lineas)} → {len(nuevo)} líneas. Commit: docs(bitacora): archivar {', '.join(sorted(por_trimestre))}")
    else:
        print("Nada escrito. Repite con --aplicar.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
