#!/usr/bin/env python3
"""¿Qué aporta el stack frente a las skills sueltas? Corre la suite de metodo en tres brazos.

  nada      sin plugins (el brazo "W/OUT" de claude plugin eval)
  terceros  solo las skills de terceros del núcleo (superpowers, ponytail), en el sha fijado
  stack     metodo + esas mismas skills

y muestra, por caso, el puntaje de cada brazo, Δ metodo (stack − terceros: lo que añade el
árbitro sobre las skills solas) y Δ total (stack − nada).

Cada corrida es una llamada real al modelo con tu cuenta: gasta uso del plan o dinero de la
API. Empieza con --dry-run y con --tag basico. Requiere Claude Code con `claude plugin eval`
(v2.1.269+). Experimental: el formato de la suite sigue https://code.claude.com/docs/en/plugin-evals.

Uso:
  python scripts/evals/comparar.py --dry-run
  python scripts/evals/comparar.py --tag basico --runs 3 --max-cost-usd 15 --scaffold \\
      --allow-tools Write Edit --modelo claude-sonnet-5-5 --juez claude-haiku-5-5
  --offline   no baja terceros: compara solo nada vs metodo (útil para probar el script)
"""
import argparse
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SUITE = ROOT / "plugins" / "metodo" / "evals"
CACHE = ROOT / ".cache" / "evals"
TERCEROS = ["superpowers", "ponytail"]


def harness():
    spec = importlib.util.spec_from_file_location("build_harness", str(ROOT / "scripts" / "build-harness.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def casos(tag=None, patron=None):
    out = []
    for case in sorted(p for p in SUITE.iterdir() if p.is_dir() and p.name != "results"):
        if not ((case / "prompt.md").exists() or (case / "case.yaml").exists()):
            continue
        texto = "".join((case / f).read_text(encoding="utf-8") for f in ("prompt.md", "case.yaml") if (case / f).exists())
        tags = set(re.findall(r"[\w-]+", " ".join(re.findall(r"^tags:\s*\[([^\]]*)\]", texto, re.M))))
        if tag and tag not in tags:
            continue
        if patron and not re.search(patron.replace("*", ".*"), case.name):
            continue
        out.append(case)
    return out


def con_plugins(prompt, plugins, case_dir):
    """prompt.md con `plugins:` apuntando a las carpetas de este brazo (rutas relativas)."""
    rel = [os.path.relpath(p, case_dir).replace("\\", "/") for p in plugins]
    linea = "plugins: " + json.dumps(rel)
    texto = prompt.read_text(encoding="utf-8") if prompt.exists() else "---\n---\n"
    if not texto.startswith("---\n"):
        texto = "---\n---\n" + texto
    cuerpo = re.sub(r"^plugins:.*\n", "", texto[4:], flags=re.M)
    return "---\n" + linea + "\n" + cuerpo


def preparar(variante, plugins, lista):
    base = CACHE / variante
    shutil.rmtree(base, ignore_errors=True)
    destinos = []
    for case in lista:
        dest = base / case.name
        shutil.copytree(case, dest, ignore=shutil.ignore_patterns("results"))
        if not plugins:
            destinos.append(dest)
            continue
        (dest / "prompt.md").write_text(con_plugins(dest / "prompt.md", plugins, dest), encoding="utf-8", newline="\n")
        destinos.append(dest)
    return destinos


def comando(case_dir, ablation, args, salida):
    cmd = ["claude", "plugin", "eval", str(case_dir / "prompt.md"), "--ablation", ablation,
           "--runs", str(args.runs), "--trust-plugin", "--no-publish", "--json", str(salida)]
    if args.max_cost_usd:
        cmd += ["--max-cost-usd", str(args.max_cost_usd)]
    if args.modelo:
        cmd += ["--model", args.modelo]
    if args.juez:
        cmd += ["--judge-model", args.juez]
    if args.scaffold:
        cmd.append("--scaffold")
    if args.allow_tools:
        cmd += ["--allow-tools", *args.allow_tools]
    return cmd


def puntajes(path):
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    c = (data.get("cases") or [{}])[0].get("aggregates") or {}
    score, delta = c.get("score"), c.get("delta")
    return {"con": score, "sin": (score - delta) if score is not None and delta is not None else None,
            "parcial": data.get("partial", False), "costo": data.get("costUsd")}


def fmt(x):
    return "  —  " if x is None else f"{x:5.2f}"


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--tag")
    ap.add_argument("--casos", help="glob sobre el nombre del caso")
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--max-cost-usd", type=float)
    ap.add_argument("--modelo")
    ap.add_argument("--juez")
    ap.add_argument("--scaffold", action="store_true")
    ap.add_argument("--allow-tools", nargs="*")
    ap.add_argument("--offline", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--json", help="guardar la tabla en JSON")
    args = ap.parse_args(argv)

    lista = casos(args.tag, args.casos)
    if not lista:
        print("No hay casos con ese filtro.")
        return 1
    metodo = ROOT / "plugins" / "metodo"
    terceros = []
    if not args.offline:
        bh = harness()
        market = json.loads((ROOT / ".claude-plugin" / "marketplace.json").read_text(encoding="utf-8"))
        entradas = {p["name"]: p for p in market["plugins"]}
        for nombre in TERCEROS:
            plugin_dir, _ = bh.resolve(dict(entradas[nombre]), CACHE / "plugins", False)
            terceros.append(plugin_dir)
    brazos = [("terceros", terceros, "with-without"), ("stack", [metodo] + terceros, "none")]
    preparados = {v: preparar(v, p, lista) for v, p, _ in brazos}

    filas = []
    for i, case in enumerate(lista):
        fila = {"caso": case.name}
        for variante, plugins, ablation in brazos:
            dest = preparados[variante][i]
            salida = CACHE / "resultados" / f"{variante}-{case.name}.json"
            salida.parent.mkdir(parents=True, exist_ok=True)
            if not plugins:
                # Sin plugins no hay brazo "con": el baseline sale de "stack" con ablación.
                fila[variante] = None
                continue
            cmd = comando(dest, ablation if terceros else "with-without", args, salida)
            print("$ " + " ".join(cmd))
            if args.dry_run:
                continue
            subprocess.run(cmd, cwd=str(ROOT))
            fila[variante] = puntajes(salida)
        filas.append(fila)
    if args.dry_run:
        print(f"(dry-run) {len(lista)} caso(s) preparados en {CACHE.relative_to(ROOT).as_posix()}/; nada se corrió.")
        return 0

    print(f"\n{'caso':38} {'nada':>6} {'terceros':>9} {'stack':>6} {'Δ metodo':>9} {'Δ total':>8}")
    for f in filas:
        t, s = f.get("terceros") or {}, f.get("stack") or {}
        nada = t.get("sin") if t else s.get("sin")
        dm = (s["con"] - t["con"]) if s.get("con") is not None and t.get("con") is not None else None
        dt = (s["con"] - nada) if s.get("con") is not None and nada is not None else None
        print(f"{f['caso']:38} {fmt(nada):>6} {fmt(t.get('con')):>9} {fmt(s.get('con')):>6} {fmt(dm):>9} {fmt(dt):>8}")
    if args.json:
        Path(args.json).write_text(json.dumps(filas, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
