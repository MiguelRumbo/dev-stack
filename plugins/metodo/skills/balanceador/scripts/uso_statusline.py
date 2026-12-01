#!/usr/bin/env python3
"""Status line de Claude Code que además guarda una instantánea del uso para el balanceador.

Claude Code le pasa por stdin un JSON con rate_limits (ventanas de 5 h y 7 días del plan),
context_window y prompt_cache (https://code.claude.com/docs/en/statusline). Este script:

  1. escribe <dir>/<session_id>.json con lo último y con lo que había al empezar la sesión;
  2. escribe <dir>/ultimo.txt (líneas clave=valor) que leen los hooks de metodo en bash;
  3. imprime una línea corta: "metodo · 5h 72% ↻14:30 · 7d 41% · ctx 35% · caché 91%".

<dir> es ~/.claude/metodo-uso (o METODO_USO_DIR). No hace llamadas de red ni gasta tokens.

Uso:
  python3 uso_statusline.py                       # como statusLine.command (lee stdin)
  python3 uso_statusline.py --encadenar "<cmd>"   # además muestra antes tu status line actual
  python3 uso_statusline.py --instalar            # copia los scripts a ~/.claude/metodo y
                                                  # configura statusLine en ~/.claude/settings.json
                                                  # (respaldo previo; encadena el que tuvieras)
  python3 uso_statusline.py --desinstalar         # restaura el statusLine anterior
  python3 uso_statusline.py --mostrar-config      # imprime el bloque sin tocar nada
"""
import json
import os
import shutil
import subprocess
import sys
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import uso  # noqa: E402

DESTINO = os.path.join(os.path.expanduser("~"), ".claude", "metodo")
SETTINGS = os.path.join(os.path.expanduser("~"), ".claude", "settings.json")
ANTERIOR = os.path.join(DESTINO, "statusline-anterior.txt")
MARCA = "uso_statusline.py"
COLOR = {"ok": "32", "avisar": "33", "cerrar": "31", "detener": "1;31"}


def escribir_atomico(path, texto):
    tmp = f"{path}.{os.getpid()}.tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        f.write(texto)
    os.replace(tmp, path)


def ventanas(data):
    rl = data.get("rate_limits") or {}
    out = {}
    for nombre in ("five_hour", "seven_day", "spend_limit"):
        v = rl.get(nombre) or {}
        if v.get("used_percentage") is not None:
            out[nombre] = {"pct": float(v["used_percentage"]), "resets_at": v.get("resets_at")}
    return out


def instantanea(data, cfg):
    cw = data.get("context_window") or {}
    pc = data.get("prompt_cache") or {}
    ultimo = dict(ventanas(data))
    ultimo["contexto_pct"] = cw.get("used_percentage")
    ultimo["contexto_tamano"] = cw.get("context_window_size")
    if pc:
        ultimo["cache"] = {k: pc.get(k) for k in ("hit_ratio", "warm", "ttl", "misses", "requests")}
    ultimo["costo_usd_estimado"] = (data.get("cost") or {}).get("total_cost_usd")
    niveles = [uso.nivel_de(ultimo[v]["pct"], cfg) for v in cfg["ventanas"] if v in ultimo]
    return ultimo, uso.peor(niveles)


def guardar(data, cfg):
    base = uso.ruta(cfg, "instantaneas")
    os.makedirs(base, exist_ok=True)
    sesion = data.get("session_id") or "sin-sesion"
    path = os.path.join(base, f"{sesion}.json")
    previo = uso.leer_json(path) or {}
    ultimo, nivel = instantanea(data, cfg)
    ahora = int(time.time())
    inicio = previo.get("inicio") or {k: v for k, v in ultimo.items() if k in ("five_hour", "seven_day", "spend_limit")}
    if inicio:
        inicio.setdefault("t", ahora)
    snap = {
        "session_id": sesion,
        "transcript_path": data.get("transcript_path"),
        "proyecto": (data.get("workspace") or {}).get("project_dir") or data.get("cwd"),
        "modelo": (data.get("model") or {}).get("id"),
        "version": data.get("version"),
        "actualizado": ahora,
        "nivel": nivel,
        "inicio": inicio,
        "ultimo": ultimo,
    }
    escribir_atomico(path, json.dumps(snap, ensure_ascii=False, indent=1) + "\n")
    planes = [{"ventana": k, **ultimo[k]} for k in ("five_hour", "seven_day", "spend_limit") if k in ultimo]
    resumen = uso.texto_ventanas(planes) or "sin datos del plan"
    escribir_atomico(os.path.join(base, "ultimo.txt"),
                     f"actualizado={ahora}\nsesion={sesion}\nnivel={nivel}\nresumen={resumen}\n")
    return snap


def linea(snap, color=True):
    u = snap["ultimo"]
    partes = []
    for k, corto in (("five_hour", "5h"), ("seven_day", "7d"), ("spend_limit", "gasto")):
        if k in u:
            reinicio = f" ↻{uso.hora(u[k].get('resets_at'))}" if k == "five_hour" and u[k].get("resets_at") else ""
            partes.append(f"{corto} {u[k]['pct']:.0f}%{reinicio}")
    if u.get("contexto_pct") is not None:
        partes.append(f"ctx {float(u['contexto_pct']):.0f}%")
    c = u.get("cache") or {}
    if c.get("hit_ratio") is not None:
        partes.append(f"caché {100 * float(c['hit_ratio']):.0f}%")
    texto = "metodo · " + (" · ".join(partes) if partes else "sin datos de uso")
    nivel = snap["nivel"]
    if nivel != "ok":
        texto += f" · {nivel}"
    if color and not os.environ.get("NO_COLOR"):
        texto = f"\033[{COLOR[nivel]}m{texto}\033[0m"
    return texto


def encadenado(cmd, crudo):
    try:
        r = subprocess.run(cmd, shell=True, input=crudo, capture_output=True, text=True, timeout=5)
        return r.stdout.rstrip("\n")
    except (OSError, subprocess.SubprocessError):
        return ""


def leer_settings():
    try:
        with open(SETTINGS, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return {}


def comando_instalado(previo):
    py = "python3" if shutil.which("python3") else "python"
    cmd = f'{py} "{os.path.join(DESTINO, MARCA)}"'
    if previo:
        cmd += " --encadenar " + json.dumps(previo)
    return cmd


def instalar():
    os.makedirs(DESTINO, exist_ok=True)
    for nombre in ("uso_statusline.py", "uso.py", "puntaje.py"):
        shutil.copy2(os.path.join(AQUI, nombre), os.path.join(DESTINO, nombre))
    settings = leer_settings()
    actual = (settings.get("statusLine") or {}).get("command", "")
    previo = None if MARCA in actual else (actual or None)
    if os.path.exists(SETTINGS):
        respaldo = f"{SETTINGS}.bak-{time.strftime('%Y%m%d-%H%M%S')}"
        shutil.copy2(SETTINGS, respaldo)
        print(f"Respaldo: {respaldo}")
    nuevo = {"type": "command", "command": comando_instalado(previo)}
    # El comando anterior se guarda aparte: un campo extra en statusLine no es del esquema.
    if previo:
        escribir_atomico(ANTERIOR, previo + "\n")
    settings["statusLine"] = nuevo
    os.makedirs(os.path.dirname(SETTINGS), exist_ok=True)
    escribir_atomico(SETTINGS, json.dumps(settings, ensure_ascii=False, indent=2) + "\n")
    print(f"Scripts copiados a {DESTINO}")
    print(f"statusLine → {nuevo['command']}")
    print("Se ve desde la próxima respuesta de Claude. Al actualizar metodo, vuelve a correr --instalar.")
    return 0


def desinstalar():
    settings = leer_settings()
    sl = settings.get("statusLine") or {}
    if MARCA not in sl.get("command", ""):
        print("El statusLine actual no es el de metodo; no toco nada.")
        return 0
    try:
        with open(ANTERIOR, encoding="utf-8") as f:
            previo = f.read().strip()
    except OSError:
        previo = ""
    if previo:
        settings["statusLine"] = {"type": "command", "command": previo}
    else:
        settings.pop("statusLine", None)
    escribir_atomico(SETTINGS, json.dumps(settings, ensure_ascii=False, indent=2) + "\n")
    print("statusLine restaurado" + (f": {previo}" if previo else " (sin status line)."))
    return 0


def main(argv):
    for flujo in (sys.stdout, sys.stderr):
        try:
            flujo.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    if "--instalar" in argv:
        return instalar()
    if "--desinstalar" in argv:
        return desinstalar()
    if "--mostrar-config" in argv:
        actual = (leer_settings().get("statusLine") or {}).get("command", "")
        previo = None if MARCA in actual else (actual or None)
        print(json.dumps({"statusLine": {"type": "command", "command": comando_instalado(previo)}}, indent=2))
        return 0
    cadena = None
    if "--encadenar" in argv:
        i = argv.index("--encadenar")
        cadena = argv[i + 1] if i + 1 < len(argv) else None
    cadena = cadena or os.environ.get("METODO_STATUSLINE_ENCADENAR")
    crudo = sys.stdin.read()
    try:
        data = json.loads(crudo) if crudo.strip() else {}
    except ValueError:
        data = {}
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    proyecto = (data.get("workspace") or {}).get("project_dir") or data.get("cwd")
    try:
        snap = guardar(data, uso.cargar_config(proyecto))
        propia = linea(snap)
    except OSError as e:
        propia = f"metodo · sin instantánea ({e.__class__.__name__})"
    if cadena:
        otra = encadenado(cadena, crudo)
        if otra:
            print(otra)
    print(propia)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
