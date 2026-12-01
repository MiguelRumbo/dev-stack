#!/usr/bin/env python3
"""Puntaje del balanceador: A + 2*R + I + C + V, tier y reglas. Solo stdlib, Python 3.8+.

Uso:
  python3 puntaje.py A1 R2 I0 C1 V1           # una tarea
  python3 puntaje.py --plan docs/planes/x.md  # todas las tareas con puntaje del plan
  añade --json para salida máquina

En el plan, cada tarea lleva su puntaje como `A1 R2 I0 C1 V1 = 7`; el título de la tarea es
el encabezado Markdown más cercano por encima.
"""
import argparse
import json
import re
import sys

FACTORES = "ARICV"
PATRON = re.compile(r"\bA([0-3])\s*R([0-3])\s*I([0-3])\s*C([0-3])\s*V([0-3])\b")
TIERS = [  # (máximo inclusivo, tier)
    (4, "ligero"), (8, "medio"), (12, "alto"), (18, "critico"),
]
ORDEN = ["ligero", "medio", "alto", "critico"]
MODELO = {
    "ligero": {"claude": "haiku · low", "codex": "reasoning_effort: low", "antigravity": "flash_lite"},
    "medio": {"claude": "sonnet · medium", "codex": "reasoning_effort: medium", "antigravity": "flash"},
    "alto": {"claude": "opus · high", "codex": "reasoning_effort: high", "antigravity": "pro"},
    "critico": {"claude": "opus · xhigh", "codex": "reasoning_effort: xhigh", "antigravity": "pro"},
}
PRESUPUESTO_RONDA = 30


def tier_de(total):
    for tope, nombre in TIERS:
        if total <= tope:
            return nombre
    return "critico"


def evaluar(a, r, i, c, v):
    """Devuelve el dict de una tarea con las reglas del balanceador ya aplicadas."""
    total = a + 2 * r + i + c + v
    tier = tier_de(total)
    reglas = []
    if r == 3 and ORDEN.index(tier) < ORDEN.index("alto"):
        tier = "alto"
        reglas.append("R=3: mínimo tier alto")
    delegar = total > 2
    if not delegar:
        reglas.append("puntaje <= 2: hazla en el hilo principal, no delegues")
    partir = tier == "critico"
    if partir:
        reglas.append("crítico: pártela en 2-3 tareas; si no se puede, revisión independiente obligatoria")
    return {
        "puntaje": {"A": a, "R": r, "I": i, "C": c, "V": v},
        "total": total,
        "tier": tier,
        "delegar": delegar,
        "partir": partir,
        "modelo": MODELO[tier],
        "reglas": reglas,
    }


def leer_plan(ruta):
    tareas, titulo = [], ""
    with open(ruta, encoding="utf-8") as f:
        for n, linea in enumerate(f, 1):
            if linea.startswith("#"):
                titulo = linea.lstrip("#").strip()
            m = PATRON.search(linea)
            if m:
                t = evaluar(*(int(x) for x in m.groups()))
                t["titulo"] = titulo or f"línea {n}"
                t["linea"] = n
                tareas.append(t)
    return tareas


def lotes(tareas, tope=PRESUPUESTO_RONDA):
    """Agrupa las tareas delegables en lotes cuya suma no pase del presupuesto por ronda."""
    out, actual, suma = [], [], 0
    for t in tareas:
        if not t["delegar"]:
            continue
        if actual and suma + t["total"] > tope:
            out.append(actual)
            actual, suma = [], 0
        actual.append(t)
        suma += t["total"]
    if actual:
        out.append(actual)
    return out


def parse_args(argv):
    ap = argparse.ArgumentParser(description="Puntaje del balanceador (metodo).")
    ap.add_argument("factores", nargs="*", help="A1 R2 I0 C1 V1")
    ap.add_argument("--plan", help="plan Markdown con puntajes")
    ap.add_argument("--json", action="store_true")
    return ap.parse_args(argv)


def factores_de(tokens):
    m = PATRON.search(" ".join(tokens))
    if not m:
        raise SystemExit("Formato: A<0-3> R<0-3> I<0-3> C<0-3> V<0-3>  (por ejemplo A1 R2 I0 C1 V1)")
    return [int(x) for x in m.groups()]


def main(argv=None):
    args = parse_args(argv if argv is not None else sys.argv[1:])
    if args.plan:
        tareas = leer_plan(args.plan)
        grupos = lotes(tareas)
        if args.json:
            print(json.dumps({"tareas": tareas, "lotes": [[t["linea"] for t in g] for g in grupos]},
                             ensure_ascii=False, indent=2))
            return 0
        if not tareas:
            print("No encontré puntajes `A_ R_ I_ C_ V_` en el plan.")
            return 1
        for t in tareas:
            marca = "" if t["delegar"] else "  (no delegar)"
            print(f"{t['total']:>2} {t['tier']:8} {t['modelo']['claude']:16} {t['titulo']}{marca}")
            for r in t["reglas"]:
                print(f"     · {r}")
        for n, g in enumerate(grupos, 1):
            print(f"Lote {n}: suma {sum(t['total'] for t in g)} · tareas en líneas {', '.join(str(t['linea']) for t in g)}")
        return 0
    t = evaluar(*factores_de(args.factores))
    if args.json:
        print(json.dumps(t, ensure_ascii=False, indent=2))
        return 0
    p = t["puntaje"]
    print(f"A{p['A']} R{p['R']} I{p['I']} C{p['C']} V{p['V']} = {t['total']} → {t['tier']}")
    print("  Claude Code: {claude} · Codex: {codex} · Antigravity: {antigravity}".format(**t["modelo"]))
    for r in t["reglas"]:
        print(f"  · {r}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
