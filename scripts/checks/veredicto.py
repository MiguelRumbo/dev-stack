#!/usr/bin/env python3
"""Veredicto de seguridad del PR mensual a partir del resumen de update-pins.py.

  rojo      prompt injection crítica, un sha fuera de la historia de upstream, o el cambio
            toca rutas que una actualización no debería tocar. El estado "seguridad" del
            commit queda en failure y el PR se abre como borrador.
  amarillo  cambian hooks, manifiestos o scripts de terceros, o hay hallazgos altos: el estado
            queda en success pero el PR pide revisar esas líneas.
  verde     nada de lo anterior.

Uso: python scripts/checks/veredicto.py seguridad.json --rutas ok|fuera [--ci verde|rojo]
Imprime líneas `clave=valor` para $GITHUB_OUTPUT: seguridad, motivo, estado y descripcion.
"""
import argparse
import json
import sys


def veredicto(seg, rutas_ok=True, ci="verde"):
    motivos_rojo, motivos_amarillo = [], []
    if seg.get("critico"):
        motivos_rojo.append(f"{seg['critico']} hallazgo(s) crítico(s)")
    if seg.get("skillspector"):
        motivos_rojo.append(f"SkillSpector bloqueó {len(seg['skillspector'])} dependencia(s)")
    fuera = [p for p in seg.get("procedencia", [])
             if p.get("estado") == "fuera-de-la-historia" and p.get("cual", "nuevo") == "nuevo"]
    if fuera:
        motivos_rojo.append(f"{len(fuera)} sha fuera de la historia de upstream")
    if not rutas_ok:
        motivos_rojo.append("cambia rutas fuera de lo esperado")
    if seg.get("alto"):
        motivos_amarillo.append(f"{seg['alto']} hallazgo(s) alto(s)")
    if seg.get("auto"):
        motivos_amarillo.append(f"{seg['auto']} hook(s) o manifiesto(s) cambiados")
    if seg.get("scripts"):
        motivos_amarillo.append(f"{seg['scripts']} script(s) cambiados")
    if motivos_rojo:
        nivel, motivo = "rojo", "; ".join(motivos_rojo + motivos_amarillo)
    elif motivos_amarillo:
        nivel, motivo = "amarillo", "; ".join(motivos_amarillo)
    else:
        nivel, motivo = "verde", "sin hallazgos"
    estado = "success" if nivel != "rojo" and ci == "verde" else "failure"
    texto = {"verde": "Sin hallazgos", "amarillo": "Revisar: " + motivo, "rojo": "Bloqueado: " + motivo}[nivel]
    if ci != "verde":
        texto = "CI rojo. " + texto
    return {"seguridad": nivel, "motivo": motivo, "estado": estado, "descripcion": texto[:140]}


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("seguridad")
    ap.add_argument("--rutas", default="ok", choices=["ok", "fuera"])
    ap.add_argument("--ci", default="verde")
    args = ap.parse_args(argv)
    with open(args.seguridad, encoding="utf-8") as f:
        seg = json.load(f)
    for k, v in veredicto(seg, args.rutas == "ok", args.ci or "verde").items():
        print(f"{k}={v.replace(chr(10), ' ')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
