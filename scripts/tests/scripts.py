#!/usr/bin/env python3
"""Pruebas de los scripts de las skills de metodo, sin red ni modelo.

Uso: python scripts/tests/scripts.py
Cubre: puntaje, uso (Claude Code, Codex, Gemini, niveles, ronda), status line, imports
cruzados, scaffold de /metodo:init, bitácora (entrada y archivo) y lecciones.
"""
import argparse
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILLS = ROOT / "plugins" / "metodo" / "skills"
results = []


def check(name, cond, detail=""):
    results.append(bool(cond))
    print(f"  {'ok   ' if cond else 'FALLO'} {name}" + ("" if cond or not detail else f"  → {detail}"))


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(path.parent))
    spec.loader.exec_module(mod)
    return mod


def run(script, *args, cwd=None, stdin="", env=None):
    e = dict(os.environ)
    e.update(env or {})
    r = subprocess.run([sys.executable, str(script), *args], cwd=cwd, input=stdin, capture_output=True,
                       text=True, encoding="utf-8", env=e)
    return r.returncode, r.stdout + r.stderr


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def jsonl(path, rows):
    write(path, "\n".join(json.dumps(r) for r in rows) + "\n")


def test_puntaje(tmp):
    print("puntaje.py")
    p = load(SKILLS / "balanceador" / "scripts" / "puntaje.py", "puntaje")
    t = p.evaluar(1, 3, 0, 0, 0)
    check("R=3 sube a alto aunque el total sea 7", t["tier"] == "alto" and t["total"] == 7)
    check("puntaje 2: no se delega", p.evaluar(0, 0, 1, 1, 0)["delegar"] is False)
    check("13 o más: crítico y partir", p.evaluar(3, 3, 2, 2, 2)["partir"] is True)
    plan = tmp / "plan.md"
    write(plan, "# Plan\n\n### 1. Login\nA1 R3 I1 C1 V1 = 10\n\n### 2. Docs\nA0 R0 I0 C1 V0\n\n"
                "### 3. API\nA2 R2 I2 C2 V2 = 12\n\n### 4. UI\nA2 R1 I2 C2 V3 = 11\n\n### 5. Tipos\nA1 R1 I1 C1 V1\n")
    tareas = p.leer_plan(str(plan))
    check("lee 5 tareas con su título", len(tareas) == 5 and tareas[0]["titulo"].endswith("Login"))
    lotes = p.lotes(tareas)
    check("lotes de ~30 sin la tarea de puntaje ≤ 2", [sum(t["total"] for t in g) for g in lotes] == [22, 17])


def assistant(mid, model, inp, out, read, w5=0, w1=0):
    return {"type": "assistant", "requestId": "r-" + mid, "message": {
        "id": mid, "model": model, "usage": {
            "input_tokens": inp, "output_tokens": out, "cache_read_input_tokens": read,
            "cache_creation_input_tokens": w5 + w1,
            "cache_creation": {"ephemeral_5m_input_tokens": w5, "ephemeral_1h_input_tokens": w1}}}}


def test_uso(tmp):
    print("uso.py")
    uso = load(SKILLS / "balanceador" / "scripts" / "uso.py", "uso")
    proyecto = tmp / "proyecto"
    proyecto.mkdir()
    snaps = tmp / "snaps"
    os.environ["METODO_USO_DIR"] = str(snaps)
    os.environ["XDG_CONFIG_HOME"] = str(tmp / "xdg")
    cfg = uso.cargar_config(str(proyecto))

    tr = tmp / "claude" / "-proyecto" / "s1.jsonl"
    jsonl(tr, [
        {"type": "user", "message": {"content": "hola"}},
        assistant("m1", "claude-opus-5-5", 10, 5, 1000, w1=200),
        assistant("m1", "claude-opus-5-5", 10, 40, 1000, w1=200),  # mismo mensaje, otro bloque
        assistant("m2", "claude-opus-5-5", 20, 30, 1200),
        {"type": "assistant", "message": {"id": "x", "model": "<synthetic>", "usage": {"input_tokens": 999}}},
    ])
    jsonl(tr.parent / "s1" / "subagents" / "agent-abc.jsonl", [assistant("m3", "claude-haiku-5-5", 100, 50, 0, w5=500)])
    write(tr.parent / "s1" / "subagents" / "agent-abc.meta.json", json.dumps({"agentType": "metodo:explorador"}))
    t = uso.con_metricas(uso.tokens_claude(str(tr)), cfg)
    tot = t["total"]
    check("dedupe por mensaje: salida = máximo del bloque (40), no la suma", tot["salida"] == 40 + 30 + 50, tot["salida"])
    check("ignora <synthetic> y suma subagentes", tot["entrada"] == 130 and tot["peticiones"] == 3, tot)
    check("subagente con su tipo desde .meta.json", "subagente:metodo:explorador" in t["por_agente"])
    m = t["por_modelo"]["claude-opus-5-5"]["metricas"]
    # opus 5.5: lectura 0.05, escritura 1h 2.0 → (30 + 2200*0.05 + 200*2) / 2430
    esperado = round(100 * (1 - (30 + 2200 * 0.05 + 200 * 2.0) / 2430), 1)
    check("ahorro equivalente con el peso de lectura del modelo", m["ahorro_pct"] == esperado, (m, esperado))

    def snap(pct5, pct7, edad=0, sesion="s1"):
        snaps.mkdir(exist_ok=True)
        data = {"session_id": sesion, "transcript_path": str(tr), "actualizado": int(time.time()) - edad,
                "ultimo": {"five_hour": {"pct": pct5, "resets_at": int(time.time()) + 3600},
                           "seven_day": {"pct": pct7, "resets_at": int(time.time()) + 86400},
                           "contexto_pct": 40, "cache": {"hit_ratio": 0.9, "warm": True, "ttl": "1h"}}}
        write(snaps / f"{sesion}.json", json.dumps(data))

    A = argparse.Namespace(proveedor="auto", sesion="s1", transcript=None, archivo=None, proyecto=str(proyecto),
                           tiers=None, plan=None)

    snap(72, 30)
    d = uso.evaluar(uso.recolectar(A, cfg), cfg)
    check("5h 72% → avisar", d["nivel"] == "avisar", d["nivel"])
    snap(50, 96)
    check("la ventana más llena manda (7d 96% → detener)", uso.evaluar(uso.recolectar(A, cfg), cfg)["nivel"] == "detener")
    snap(90, 10, edad=3600)
    d = uso.evaluar(uso.recolectar(A, cfg), cfg)
    check("instantánea vieja: no se usa para el nivel", d["ventanas"] == [] and d["nivel"] == "ok", d["ventanas"])
    write(proyecto / ".metodo" / "uso.json", json.dumps({"umbrales": {"avisar": 50}}))
    cfg2 = uso.cargar_config(str(proyecto))
    snap(55, 10)
    check(".metodo/uso.json del proyecto cambia el umbral", uso.evaluar(uso.recolectar(A, cfg2), cfg2)["nivel"] == "avisar")
    check("y conserva el resto de los valores por defecto", cfg2["umbrales"]["cerrar"] == 85)

    snap(60, 10)
    d = uso.evaluar(uso.recolectar(A, cfg), cfg)
    r = uso.ronda(d, cfg, ["alto", "alto", "medio"])
    check("ronda de 15% con 15% disponible: cabe", r["cabe"] is True, r)
    r = uso.ronda(d, cfg, ["alto", "alto", "medio", "ligero"])
    check("una tarea más: entran 3, espera 1", r["cabe"] is False and r["esperan"] == ["ligero"], r)
    code, out = run(SKILLS / "balanceador" / "scripts" / "uso.py", "linea", "--sesion", "s1", cwd=proyecto)
    check("linea: formato para la bitácora", code == 0 and out.startswith("**Consumo:**") and "5h 60%" in out, out)
    code, out = run(SKILLS / "balanceador" / "scripts" / "uso.py", "estado", "--sesion", "${CLAUDE_SESSION_ID}", cwd=proyecto)
    check("estado: ${CLAUDE_SESSION_ID} sin sustituir = sesión más reciente", code == 0 and "Plan: 5h 60%" in out, out)

    shutil.rmtree(snaps)
    rollout = tmp / "codex" / "2026" / "12" / "01" / "rollout-x.jsonl"
    jsonl(rollout, [
        {"type": "session_meta", "payload": {"cwd": str(proyecto)}},
        {"type": "turn_context", "payload": {"model": "gpt-5.5-codex"}},
        {"type": "event_msg", "payload": {"type": "token_count", "info": {
            "total_token_usage": {"input_tokens": 16000, "cached_input_tokens": 4000, "output_tokens": 300},
            "last_token_usage": {"input_tokens": 13000}, "model_context_window": 260000},
            "rate_limits": {"primary": {"used_percent": 88.0, "window_minutes": 300, "resets_at": 1},
                            "secondary": {"used_percent": 20.0, "window_minutes": 10080, "resets_at": 2}}}},
    ])
    cfg3 = uso.mezclar(cfg, {"rutas": {"codex": str(tmp / "codex"), "claude": str(tmp / "nada")}})

    C = argparse.Namespace(**dict(vars(A), sesion=None))

    d = uso.evaluar(uso.recolectar(C, cfg3), cfg3)
    check("Codex: rate_limits primary 88% → cerrar", d["proveedor"] == "codex" and d["nivel"] == "cerrar", (d["proveedor"], d["nivel"]))
    check("Codex: entrada sin caché = input - cached", d["tokens"]["total"]["entrada"] == 12000 and d["tokens"]["total"]["cache_lectura"] == 4000)

    sesion_g = tmp / "gemini" / "h" / "chats" / "session-1.json"
    write(sesion_g, json.dumps({"projectHash": "x", "messages": [
        {"type": "user"}, {"type": "gemini", "model": "gemini-3-pro", "tokens": {"input": 1000, "output": 50, "cached": 800, "thoughts": 10}}]}))
    cfg4 = uso.mezclar(cfg3, {"rutas": {"codex": str(tmp / "nada")}, "presupuesto_tokens": {"sesion": 1200}})
    cfg4["rutas"]["gemini"] = str(tmp / "gemini")
    d = uso.evaluar(uso.recolectar(C, cfg4), cfg4)
    check("Gemini: sin % del plan, usa presupuesto_tokens (1060/1200 → cerrar)",
          d["proveedor"] == "gemini" and d["nivel"] == "cerrar", (d["proveedor"], d["ventanas"]))
    del os.environ["METODO_USO_DIR"]


def test_statusline(tmp):
    print("uso_statusline.py")
    script = SKILLS / "balanceador" / "scripts" / "uso_statusline.py"
    home = tmp / "home"
    home.mkdir()
    env = {"HOME": str(home), "USERPROFILE": str(home), "METODO_USO_DIR": str(tmp / "snaps2"),
           "XDG_CONFIG_HOME": str(tmp / "xdg"), "NO_COLOR": "1"}
    entrada = {"session_id": "abc", "transcript_path": "/x.jsonl", "workspace": {"project_dir": str(tmp)},
               "model": {"id": "claude-opus-5-5"}, "context_window": {"used_percentage": 35},
               "prompt_cache": {"hit_ratio": 0.91, "warm": True, "ttl": "1h"},
               "rate_limits": {"five_hour": {"used_percentage": 86.4, "resets_at": int(time.time()) + 600},
                               "seven_day": {"used_percentage": 41.2, "resets_at": int(time.time()) + 9000}}}
    code, out = run(script, stdin=json.dumps(entrada), env=env)
    check("imprime 5h, 7d, contexto, caché y nivel", code == 0 and "5h 86%" in out and "7d 41%" in out
          and "ctx 35%" in out and "caché 91%" in out and "cerrar" in out, out)
    snap = json.loads((tmp / "snaps2" / "abc.json").read_text(encoding="utf-8"))
    check("instantánea por sesión con inicio y último", snap["inicio"]["five_hour"]["pct"] == 86.4 and snap["nivel"] == "cerrar")
    ultimo = (tmp / "snaps2" / "ultimo.txt").read_text(encoding="utf-8")
    check("ultimo.txt clave=valor para los hooks", "nivel=cerrar" in ultimo and "resumen=5h 86%" in ultimo, ultimo)
    entrada["rate_limits"]["five_hour"]["used_percentage"] = 90
    run(script, stdin=json.dumps(entrada), env=env)
    snap = json.loads((tmp / "snaps2" / "abc.json").read_text(encoding="utf-8"))
    check("conserva el % del inicio de la sesión", snap["inicio"]["five_hour"]["pct"] == 86.4 and snap["ultimo"]["five_hour"]["pct"] == 90)
    code, out = run(script, "--encadenar", "echo mi-status", stdin="{}", env=env)
    check("--encadenar muestra primero el status line anterior", code == 0 and out.splitlines()[0] == "mi-status", out)
    code, out = run(script, stdin="no es json", env=env)
    check("stdin inválido no rompe el status line", code == 0 and "metodo" in out, out)

    settings = home / ".claude" / "settings.json"
    write(settings, json.dumps({"statusLine": {"type": "command", "command": "~/mio.sh"}, "otra": 1}))
    code, out = run(script, "--instalar", env=env)
    s = json.loads(settings.read_text(encoding="utf-8"))
    check("--instalar copia los scripts y encadena el anterior",
          code == 0 and (home / ".claude" / "metodo" / "uso.py").exists() and "uso_statusline.py" in s["statusLine"]["command"]
          and "~/mio.sh" in s["statusLine"]["command"] and s["otra"] == 1, out)
    check("--instalar deja respaldo de settings.json", list((home / ".claude").glob("settings.json.bak-*")))
    check("--instalar no añade campos ajenos al esquema", set(s["statusLine"]) == {"type", "command"}, s["statusLine"])
    code, out = run(script, "--instalar", env=env)
    s = json.loads(settings.read_text(encoding="utf-8"))
    check("instalar dos veces no se encadena a sí mismo", s["statusLine"]["command"].count("uso_statusline.py") == 1, s)
    code, out = run(script, "--desinstalar", env=env)
    s = json.loads(settings.read_text(encoding="utf-8"))
    check("--desinstalar restaura el status line anterior", s["statusLine"]["command"] == "~/mio.sh", s)


def test_imports(tmp):
    print("check_imports.py")
    script = SKILLS / "arquitectura-modular" / "scripts" / "check_imports.py"
    r = tmp / "app"
    write(r / "src/kernel/registry.ts", "export const x = 1\n")
    write(r / "src/modules/pagos/contract.ts", "export interface Pago {}\n")
    write(r / "src/modules/pagos/domain/tarifa.ts", "export const t = 1\n")
    write(r / "src/modules/envios/index.ts",
          "import { Pago } from '../pagos/contract'\n"
          "import { t } from '../pagos/domain/tarifa'\n"
          "import k from '../../kernel/registry'\n"
          "const z = require('@/modules/pagos/domain/tarifa')\n"
          "import react from 'react'\n")
    write(r / "src/modules/envios/local.ts", "import { y } from './interno'\n")
    write(r / "src/modules/avisos/servicio.py",
          "from src.modules.pagos.contract import Pago\n"
          "from src.modules.pagos.domain import tarifa\n"
          "from ..pagos.domain.tarifa import t\n"
          "import os\n")
    code, out = run(script, "--raiz", str(r), "--json")
    hallazgos = json.loads(out) if code in (0, 1) else []
    lineas = sorted((h["archivo"].rsplit("/", 1)[-1], h["linea"]) for h in hallazgos)
    check("detecta relativo, alias y Python (absoluto y relativo)",
          code == 1 and lineas == [("index.ts", 2), ("index.ts", 4), ("servicio.py", 2), ("servicio.py", 3)], out)
    check("contrato, kernel, librerías e imports propios permitidos", not any(h["linea"] in (1, 3, 5) and h["archivo"].endswith("index.ts") for h in hallazgos))
    code, out = run(script, "--raiz", str(tmp / "no-existe"))
    check("sin carpeta de módulos: sale 2", code == 2, out)


def test_scaffold(tmp):
    print("scaffold.py")
    script = SKILLS / "init" / "scripts" / "scaffold.py"
    d = tmp / "nuevo"
    d.mkdir()
    args = ["--destino", str(d), "--proyecto", "Demo", "--proposito", "Probar", "--usuario", "ana",
            "--arquitectura", "carpeta plana", "--comentarios", "minimos", "--detalle-bitacora", "detallado",
            "--main-directo", "nunca", "--gemini"]
    code, out = run(script, *args)
    agents = (d / "AGENTS.md").read_text(encoding="utf-8")
    check("crea AGENTS.md, lecciones, uso.json y GEMINI.md", code == 0 and (d / "docs/LECCIONES.md").exists()
          and (d / ".metodo/uso.json").exists() and (d / "GEMINI.md").exists(), out)
    check("rellena detalle de bitácora y usuario", "**Detalle de bitácora:** detallado" in agents
          and "[ana]" in (d / "docs/BITACORA.md").read_text(encoding="utf-8"))
    check("sin marcadores {{...}} sin rellenar", "AVISO" not in out, out)
    check("crea .gitignore mínimo", ".env*" in (d / ".gitignore").read_text(encoding="utf-8"))
    json.loads((d / ".metodo/uso.json").read_text(encoding="utf-8"))
    (d / "AGENTS.md").write_text("mío\n", encoding="utf-8")
    code, out = run(script, *args)
    check("segunda vez: no sobrescribe nada", "existe   AGENTS.md" in out and (d / "AGENTS.md").read_text(encoding="utf-8") == "mío\n", out)


def test_bitacora(tmp):
    print("entrada.py y archivar_bitacora.py")
    d = tmp / "bit"
    write(d / "AGENTS.md", "- **Detalle de bitácora:** detallado\n")
    write(d / "docs" / "BITACORA.md", "# B\n\ncabecera\n")
    code, out = run(SKILLS / "documentacion" / "scripts" / "entrada.py", "--tema", "receta nueva",
                    "--fecha", "2026-12-01", "--archivo", str(d / "docs" / "BITACORA.md"))
    texto = (d / "docs" / "BITACORA.md").read_text(encoding="utf-8")
    check("entrada: nivel tomado de AGENTS.md (detallado: proceso y cómo repetirlo)",
          code == 0 and "## 2026-12-01 — receta nueva" in texto and "**Proceso:**" in texto and "**Cómo repetirlo:**" in texto, out)
    check("entrada: no deja fences de Markdown", "```" not in texto)
    code, out = run(SKILLS / "documentacion" / "scripts" / "entrada.py", "--tema", "t", "--nivel", "breve", "--imprimir")
    check("entrada --imprimir breve", code == 0 and "**Hecho:**" in out and "**Proceso:**" not in out, out)

    b = tmp / "arch" / "docs" / "BITACORA.md"
    partes = ["# Bitácora\n\nintro\n\n"]
    for mes in range(1, 13):
        for dia in (1, 15):
            partes.append(f"## 2026-{mes:02d}-{dia:02d} — tema {mes}-{dia}\n\n" + "linea\n" * 5 + "\n")
    write(b, "".join(partes))
    script = SKILLS / "documentacion" / "scripts" / "archivar_bitacora.py"
    code, out = run(script, "--archivo", str(b), "--limite", "50", "--conservar", "4")
    check("dry-run por defecto: no escribe", code == 0 and not (b.parent / "bitacora").exists(), out)
    code, out = run(script, "--archivo", str(b), "--limite", "50", "--conservar", "4", "--aplicar")
    principal = b.read_text(encoding="utf-8")
    q1 = (b.parent / "bitacora" / "2026-Q1.md").read_text(encoding="utf-8")
    check("mueve por trimestre y conserva las últimas 4", code == 0 and principal.count("\n## 2026-") == 4
          and q1.count("## 2026-0") == 6 and "## 2026-12-15" in principal, out)
    check("índice del archivo histórico en BITACORA.md", "## Archivo histórico" in principal and "(bitacora/2026-Q3.md)" in principal)
    total = principal.count("## 2026-") + sum(p.read_text(encoding="utf-8").count("## 2026-") for p in (b.parent / "bitacora").glob("*.md"))
    check("no se pierde ninguna entrada", total == 24, total)


def test_lecciones(tmp):
    print("lecciones.py")
    script = SKILLS / "lecciones" / "scripts" / "lecciones.py"
    d = tmp / "lec"
    shutil.copy(ROOT / "plugins/metodo/templates/docs/LECCIONES.md", tmp / "plantilla.md")
    write(d / "docs" / "LECCIONES.md", (tmp / "plantilla.md").read_text(encoding="utf-8"))
    code, out = run(script, "resumen", cwd=d)
    check("la plantilla sola no tiene lecciones (el ejemplo está comentado)", code == 0 and out.strip() == "", out)
    code, out = run(script, "nueva", "--titulo", "Regenerar el cliente", "--usuario", "ana", cwd=d)
    run(script, "nueva", "--titulo", "Otra", cwd=d)
    texto = (d / "docs" / "LECCIONES.md").read_text(encoding="utf-8")
    check("nueva: numera L-0001, L-0002", code == 0 and "## L-0001 · Regenerar el cliente" in texto and "## L-0002 · Otra" in texto)
    # Solo en L-0001: la plantilla trae el mismo texto dentro de un comentario.
    cabeza, l1 = texto.split("## L-0001 · Regenerar", 1)
    l1 = l1.replace("<qué hacer distinto, una línea en imperativo>", "Corre codegen antes de los tests", 1)
    l1 = l1.replace("**Veces:** 1 · **Alcance:** proyecto", "**Veces:** 3 · **Alcance:** stack", 1)
    texto = cabeza + "## L-0001 · Regenerar" + l1
    texto += ("\n## L-0003 · Vieja\n- **Estado:** obsoleta (se quitó)\n- **Fecha:** 2025-01-01\n- **Regla:** nada\n")
    write(d / "docs" / "LECCIONES.md", texto)
    code, out = run(script, "resumen", cwd=d)
    check("resumen: solo activas, con su regla", "L-0001 · Corre codegen antes de los tests" in out and "L-0003" not in out, out)
    write(d / "docs" / "BITACORA.md", "## 2026-12-01 — x\n\n**Imprevistos:** el puerto 3000 ya estaba ocupado\n\n"
                                      "## 2026-12-02 — y\n\n**Imprevistos:** codegen → L-0001\n")
    code, out = run(script, "retro", cwd=d)
    check("retro: promueve la repetida de alcance stack", "PROMOVER A STACK  L-0001" in out, out)
    check("retro: imprevisto sin lección, y no el que ya enlaza L-0001", "puerto 3000" in out and "codegen" not in out, out)
    code, out = run(script, "validar", cwd=d)
    check("validar: detecta campos sin rellenar o faltantes", code == 1 and "L-0003" in out, out)


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    tmp = Path(tempfile.mkdtemp())
    try:
        for test in (test_puntaje, test_uso, test_statusline, test_imports, test_scaffold, test_bitacora, test_lecciones):
            sub = tmp / test.__name__
            sub.mkdir()
            test(sub)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    fails = results.count(False)
    print(f"scripts.py: {results.count(True)} ok, {fails} fallo(s)")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
