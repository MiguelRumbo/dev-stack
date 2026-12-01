#!/usr/bin/env python3
"""Uso del plan y consumo de tokens para el balanceador. Solo stdlib, Python 3.8+.

Subcomandos:
  estado   % usado del plan (5 h y 7 días), contexto y caché, con el nivel de acción
           (ok | avisar | cerrar | detener) y qué hacer en cada uno.
  ronda    ¿cabe la próxima ronda de subagentes antes del umbral? Con --tiers o --plan.
  tokens   tokens de una sesión: entrada, salida, caché (lectura y escritura), por modelo y
           por agente, y cuánto ayudó la caché como métrica (no como precio).
  linea    una línea "Consumo:" lista para la bitácora.
  config   la configuración efectiva (defaults + usuario + proyecto).

Fuentes por proveedor:
  claude  instantánea que escribe uso_statusline.py (rate limits del plan, contexto, caché) y
          el transcript de la sesión (~/.claude/projects/<proyecto>/<sesion>.jsonl, más
          <sesion>/subagents/*.jsonl).
  codex   el rollout más reciente en ~/.codex/sessions (eventos token_count con rate_limits).
  gemini  el archivo de sesión más reciente en ~/.gemini/tmp/*/chats (tokens por mensaje; no
          trae % del plan: se usa presupuesto_tokens de la configuración).

Configuración (se mezclan en este orden; gana la última):
  1. valores por defecto de este archivo
  2. ~/.config/metodo/uso.json            (cuenta y plan: lo que es tuyo)
  3. <proyecto>/.metodo/uso.json          (umbrales y reserva del proyecto)
"""
import argparse
import glob
import hashlib
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import puntaje  # noqa: E402

DEFAULTS = {
    # % del plan a partir del cual cambia el nivel. Se compara con la ventana más llena.
    "umbrales": {"avisar": 70, "cerrar": 85, "detener": 95},
    # % que siempre se deja libre para cerrar bien: escribir estado, bitácora y commit.
    "reserva_pct": 10,
    # Ventanas del plan que cuentan. spend_limit aplica detrás de un Claude apps gateway.
    "ventanas": ["five_hour", "seven_day", "spend_limit"],
    # Costo estimado de UNA tarea delegada, en % de la ventana de 5 h. Calibra con
    # `uso.py estado` antes y después de unas cuantas rondas reales.
    "costo_estimado_pct": {"ligero": 1, "medio": 3, "alto": 6, "critico": 10},
    "contexto": {"avisar": 70, "compactar": 85},
    # Para proveedores sin % de plan (Gemini, API sin rate_limits): tokens por sesión.
    "presupuesto_tokens": {"sesion": None},
    # Pesos para la métrica "equivalente en tokens de entrada" (multiplicadores de la API de
    # Claude respecto del precio de entrada). No es precio: sirve para comparar sesiones.
    "pesos_cache": {
        "lectura": 0.1,
        "escritura_5m": 1.25,
        "escritura_1h": 2.0,
        "lectura_por_modelo": {
            "claude-opus-5-5": 0.05, "claude-sonnet-5-5": 0.05,
            "claude-fable-5-1": 0.025, "claude-fable-5-2": 0.025,
            "claude-mythos-5-1": 0.025, "claude-mythos-5-2": 0.025,
        },
    },
    # Minutos que una instantánea del status line se considera vigente.
    "vigencia_min": 30,
    "rutas": {
        "instantaneas": "~/.claude/metodo-uso",
        "claude": "~/.claude/projects",
        "codex": "~/.codex/sessions",
        "gemini": "~/.gemini/tmp",
    },
}
NIVELES = ["ok", "avisar", "cerrar", "detener"]
QUE_HACER = {
    "ok": "Reparto normal según el puntaje.",
    "avisar": "Máximo 2 subagentes en paralelo, ninguna tarea crítica nueva y estado para "
              "retomar al cerrar cada tarea.",
    "cerrar": "No empieces tareas nuevas. Termina la que está en curso, escribe 'Estado para "
              "retomar' en el plan y la entrada de bitácora, y commitea.",
    "detener": "Para ya: deja el estado para retomar en el plan (aunque sea breve) y avisa al "
               "usuario cuándo se reinicia la ventana.",
}
NOMBRE_VENTANA = {"five_hour": "5h", "seven_day": "7d", "spend_limit": "gasto"}


# ---------- configuración ----------

def mezclar(base, extra):
    out = dict(base)
    for k, v in (extra or {}).items():
        out[k] = mezclar(out[k], v) if isinstance(v, dict) and isinstance(out.get(k), dict) else v
    return out


def leer_json(ruta):
    try:
        with open(os.path.expanduser(ruta), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def cargar_config(proyecto=None):
    cfg = DEFAULTS
    home = os.environ.get("XDG_CONFIG_HOME") or os.path.join(os.path.expanduser("~"), ".config")
    for ruta in (os.path.join(home, "metodo", "uso.json"),
                 os.path.join(proyecto or os.getcwd(), ".metodo", "uso.json")):
        data = leer_json(ruta)
        if isinstance(data, dict):
            cfg = mezclar(cfg, data)
    return cfg


def ruta(cfg, clave):
    override = os.environ.get("METODO_USO_DIR") if clave == "instantaneas" else None
    return os.path.expanduser(override or cfg["rutas"][clave])


# ---------- nivel ----------

def nivel_de(pct, cfg):
    if pct is None:
        return "ok"
    u = cfg["umbrales"]
    if pct >= u["detener"]:
        return "detener"
    if pct >= u["cerrar"]:
        return "cerrar"
    if pct >= u["avisar"]:
        return "avisar"
    return "ok"


def peor(niveles):
    return max(niveles, key=NIVELES.index) if niveles else "ok"


def hora(epoch):
    if not epoch:
        return ""
    t = time.localtime(float(epoch))
    hoy = time.localtime()
    return time.strftime("%H:%M" if t[:3] == hoy[:3] else "%d/%m %H:%M", t)


# ---------- Claude Code: instantáneas del status line ----------

def instantanea(cfg, sesion=None):
    base = ruta(cfg, "instantaneas")
    if sesion:
        data = leer_json(os.path.join(base, f"{sesion}.json"))
        if data:
            return data
    archivos = sorted(glob.glob(os.path.join(base, "*.json")), key=os.path.getmtime, reverse=True)
    return leer_json(archivos[0]) if archivos else None


def vigente(snap, cfg):
    return bool(snap) and time.time() - snap.get("actualizado", 0) <= cfg["vigencia_min"] * 60


def ventanas_de(snap, cfg):
    """[{'ventana', 'pct', 'resets_at'}] de las ventanas configuradas que traiga la instantánea."""
    out = []
    for nombre in cfg["ventanas"]:
        v = (snap.get("ultimo") or {}).get(nombre) or {}
        if v.get("pct") is not None:
            out.append({"ventana": nombre, "pct": float(v["pct"]), "resets_at": v.get("resets_at")})
    return out


# ---------- tokens ----------

def vacio():
    return {"entrada": 0, "salida": 0, "cache_lectura": 0, "cache_escritura_5m": 0,
            "cache_escritura_1h": 0, "peticiones": 0}


def sumar(acc, u):
    for k in acc:
        acc[k] += u.get(k, 0)


def uso_claude(u):
    cc = u.get("cache_creation") or {}
    e5 = cc.get("ephemeral_5m_input_tokens")
    e1 = cc.get("ephemeral_1h_input_tokens")
    total_w = u.get("cache_creation_input_tokens", 0) or 0
    if e5 is None and e1 is None:
        e5, e1 = total_w, 0  # sin desglose: se cuenta como 5 min
    return {"entrada": u.get("input_tokens", 0) or 0, "salida": u.get("output_tokens", 0) or 0,
            "cache_lectura": u.get("cache_read_input_tokens", 0) or 0,
            "cache_escritura_5m": e5 or 0, "cache_escritura_1h": e1 or 0}


def leer_transcript(path):
    """{(clave de mensaje): (modelo, usage)} tomando el máximo por campo: un mensaje aparece en
    varias líneas (una por bloque) y la salida crece hasta la última."""
    mensajes = {}
    try:
        f = open(path, encoding="utf-8", errors="replace")
    except OSError:
        return mensajes
    with f:
        for n, linea in enumerate(f):
            try:
                d = json.loads(linea)
            except ValueError:
                continue
            if d.get("type") != "assistant":
                continue
            msg = d.get("message") or {}
            usage = msg.get("usage")
            modelo = msg.get("model") or "?"
            if not usage or modelo == "<synthetic>":
                continue
            clave = msg.get("id") or d.get("requestId") or d.get("uuid") or f"linea-{n}"
            u = uso_claude(usage)
            prev = mensajes.get(clave)
            if prev:
                u = {k: max(u[k], prev[1][k]) for k in u}
            mensajes[clave] = (modelo, u)
    return mensajes


def nombre_subagente(path):
    meta = path[:-len(".jsonl")] + ".meta.json"
    data = leer_json(meta) or {}
    for k in ("agentType", "subagent_type", "agent_type", "name"):
        if data.get(k):
            return str(data[k])
    base = os.path.basename(path)[:-len(".jsonl")]
    return base[len("agent-"):] if base.startswith("agent-") else base


def transcript_de(cfg, sesion, snap):
    if snap and snap.get("transcript_path") and os.path.exists(snap["transcript_path"]):
        return snap["transcript_path"]
    if sesion:
        hits = glob.glob(os.path.join(ruta(cfg, "claude"), "*", f"{sesion}.jsonl"))
        if hits:
            return hits[0]
    return None


def tokens_claude(transcript):
    resumen = {"total": vacio(), "por_modelo": {}, "por_agente": {}}

    def acumular(agente, mensajes):
        for modelo, u in mensajes.values():
            u = dict(u, peticiones=1)
            sumar(resumen["total"], u)
            sumar(resumen["por_modelo"].setdefault(modelo, vacio()), u)
            sumar(resumen["por_agente"].setdefault(agente, vacio()), u)

    acumular("principal", leer_transcript(transcript))
    carpeta = transcript[:-len(".jsonl")]
    for sub in sorted(glob.glob(os.path.join(carpeta, "subagents", "*.jsonl"))):
        acumular(f"subagente:{nombre_subagente(sub)}", leer_transcript(sub))
    return resumen


def rollout_codex(cfg, proyecto=None):
    archivos = sorted(glob.glob(os.path.join(ruta(cfg, "codex"), "**", "rollout-*.jsonl"), recursive=True),
                      key=os.path.getmtime, reverse=True)
    for path in archivos[:50]:
        if proyecto is None:
            return path
        with open(path, encoding="utf-8", errors="replace") as f:
            primera = f.readline()
        try:
            meta = json.loads(primera).get("payload") or {}
        except ValueError:
            continue
        if os.path.abspath(meta.get("cwd", "")) == os.path.abspath(proyecto):
            return path
    return archivos[0] if archivos else None


def leer_codex(path):
    info, limites, modelo = None, None, "codex"
    with open(path, encoding="utf-8", errors="replace") as f:
        for linea in f:
            try:
                d = json.loads(linea)
            except ValueError:
                continue
            p = d.get("payload") or {}
            if d.get("type") == "turn_context" and p.get("model"):
                modelo = p["model"]
            if d.get("type") == "event_msg" and p.get("type") == "token_count":
                info = p.get("info") or info
                limites = p.get("rate_limits") or limites
    resumen = {"total": vacio(), "por_modelo": {}, "por_agente": {}}
    if info:
        t = info.get("total_token_usage") or {}
        cache = t.get("cached_input_tokens", 0) or 0
        u = {"entrada": max((t.get("input_tokens", 0) or 0) - cache, 0), "salida": t.get("output_tokens", 0) or 0,
             "cache_lectura": cache, "cache_escritura_5m": 0, "cache_escritura_1h": 0, "peticiones": 0}
        sumar(resumen["total"], u)
        resumen["por_modelo"][modelo] = dict(u)
        resumen["por_agente"]["principal"] = dict(u)
        ultimo = info.get("last_token_usage") or {}
        ventana = info.get("model_context_window")
        if ventana:
            resumen["contexto_pct"] = round(100.0 * (ultimo.get("input_tokens", 0) or 0) / ventana, 1)
    ventanas = []
    for clave, nombre in (("primary", "five_hour"), ("secondary", "seven_day")):
        v = (limites or {}).get(clave) or {}
        if v.get("used_percent") is not None:
            ventanas.append({"ventana": nombre, "pct": float(v["used_percent"]), "resets_at": v.get("resets_at"),
                             "minutos": v.get("window_minutes")})
    return resumen, ventanas


def sesion_gemini(cfg, proyecto=None):
    patron = os.path.join(ruta(cfg, "gemini"), "*", "chats", "session-*.json")
    archivos = sorted(glob.glob(patron), key=os.path.getmtime, reverse=True)
    if proyecto:
        h = hashlib.sha256(os.path.abspath(proyecto).encode("utf-8")).hexdigest()
        propios = [a for a in archivos if (leer_json(a) or {}).get("projectHash") == h]
        archivos = propios or archivos
    return archivos[0] if archivos else None


def leer_gemini(path):
    data = leer_json(path) or {}
    resumen = {"total": vacio(), "por_modelo": {}, "por_agente": {}}
    for m in data.get("messages") or []:
        t = m.get("tokens")
        if not isinstance(t, dict):
            continue
        cache = t.get("cached", 0) or 0
        u = {"entrada": max((t.get("input", 0) or 0) - cache, 0), "salida": (t.get("output", 0) or 0) + (t.get("thoughts", 0) or 0),
             "cache_lectura": cache, "cache_escritura_5m": 0, "cache_escritura_1h": 0, "peticiones": 1}
        sumar(resumen["total"], u)
        sumar(resumen["por_modelo"].setdefault(m.get("model") or "gemini", vacio()), u)
        sumar(resumen["por_agente"].setdefault("principal", vacio()), u)
    return resumen


def metricas(acc, cfg, modelo=None):
    """Derivadas de un acumulado: tokens procesados, % desde caché y ahorro equivalente."""
    w = cfg["pesos_cache"]
    lectura = w["lectura"]
    for prefijo, peso in (w.get("lectura_por_modelo") or {}).items():
        if modelo and modelo.startswith(prefijo):
            lectura = peso
    procesados = acc["entrada"] + acc["cache_lectura"] + acc["cache_escritura_5m"] + acc["cache_escritura_1h"]
    equivalente = (acc["entrada"] + acc["cache_lectura"] * lectura
                   + acc["cache_escritura_5m"] * w["escritura_5m"] + acc["cache_escritura_1h"] * w["escritura_1h"])
    return {
        "procesados": procesados,
        "pct_desde_cache": round(100.0 * acc["cache_lectura"] / procesados, 1) if procesados else None,
        "equivalente_entrada": round(equivalente),
        "ahorro_equivalente": round(procesados - equivalente),
        "ahorro_pct": round(100.0 * (1 - equivalente / procesados), 1) if procesados else None,
    }


def con_metricas(resumen, cfg):
    """Añade métricas por modelo (con su peso de lectura) y un total ponderado."""
    total_eq, total_proc = 0, 0
    for modelo, acc in resumen["por_modelo"].items():
        m = metricas(acc, cfg, modelo)
        acc["metricas"] = m
        total_eq += m["equivalente_entrada"]
        total_proc += m["procesados"]
    t = resumen["total"]
    m = metricas(t, cfg)
    if total_proc:
        m["equivalente_entrada"] = total_eq
        m["ahorro_equivalente"] = total_proc - total_eq
        m["ahorro_pct"] = round(100.0 * (1 - total_eq / total_proc), 1)
    t["metricas"] = m
    for acc in resumen["por_agente"].values():
        acc["metricas"] = metricas(acc, cfg)
    return resumen


# ---------- recolección por proveedor ----------

def recolectar(args, cfg):
    proveedor = args.proveedor
    proyecto = args.proyecto or os.getcwd()
    sesion = args.sesion if args.sesion and not args.sesion.startswith("${") else None
    datos = {"proveedor": proveedor, "ventanas": [], "tokens": None, "contexto_pct": None,
             "cache": None, "fuente": None, "vigente": False}
    if proveedor in ("auto", "claude"):
        snap = instantanea(cfg, sesion)
        if snap:
            datos["proveedor"] = "claude"
            datos["vigente"] = vigente(snap, cfg)
            datos["fuente"] = f"status line ({hora(snap.get('actualizado'))})"
            if datos["vigente"]:
                datos["ventanas"] = ventanas_de(snap, cfg)
            datos["contexto_pct"] = (snap.get("ultimo") or {}).get("contexto_pct")
            datos["cache"] = (snap.get("ultimo") or {}).get("cache")
            datos["sesion"] = snap.get("session_id")
        tr = args.transcript or transcript_de(cfg, sesion, snap)
        if tr:
            datos["proveedor"] = "claude"
            datos["tokens"] = con_metricas(tokens_claude(tr), cfg)
            datos["transcript"] = tr
        if datos["fuente"] or datos["tokens"] or proveedor == "claude":
            return datos
    if proveedor in ("auto", "codex"):
        path = args.archivo or rollout_codex(cfg, proyecto)
        if path:
            resumen, ventanas = leer_codex(path)
            datos.update(proveedor="codex", tokens=con_metricas(resumen, cfg), ventanas=ventanas,
                         contexto_pct=resumen.get("contexto_pct"), fuente=path, vigente=True)
            return datos
        if proveedor == "codex":
            return datos
    if proveedor in ("auto", "gemini"):
        path = args.archivo or sesion_gemini(cfg, proyecto)
        if path:
            datos.update(proveedor="gemini", tokens=con_metricas(leer_gemini(path), cfg), fuente=path)
    return datos


def evaluar(datos, cfg):
    niveles = [nivel_de(v["pct"], cfg) for v in datos["ventanas"]]
    presupuesto = cfg["presupuesto_tokens"].get("sesion")
    if not datos["ventanas"] and presupuesto and datos["tokens"]:
        usado = datos["tokens"]["total"]["metricas"]["procesados"] + datos["tokens"]["total"]["salida"]
        pct = 100.0 * usado / presupuesto
        datos["ventanas"] = [{"ventana": "presupuesto_tokens", "pct": round(pct, 1), "resets_at": None}]
        niveles.append(nivel_de(pct, cfg))
    nivel = peor(niveles)
    datos["nivel"] = nivel
    datos["que_hacer"] = QUE_HACER[nivel]
    ctx = datos.get("contexto_pct")
    if ctx is not None and ctx >= cfg["contexto"]["compactar"]:
        datos["contexto_aviso"] = "Contexto alto: compacta en el próximo corte natural (entre tareas) o delega lo verboso."
    elif ctx is not None and ctx >= cfg["contexto"]["avisar"]:
        datos["contexto_aviso"] = "Contexto creciendo: prefiere subagentes para exploración y salidas largas."
    return datos


# ---------- salida ----------

def fmt(n):
    n = float(n or 0)
    for div, suf in ((1e6, "M"), (1e3, "k")):
        if abs(n) >= div:
            return f"{n / div:.1f}{suf}"
    return str(int(n))


def texto_ventanas(ventanas):
    partes = []
    for v in ventanas:
        nombre = NOMBRE_VENTANA.get(v["ventana"], v["ventana"])
        reinicio = f" (reinicia {hora(v['resets_at'])})" if v.get("resets_at") else ""
        partes.append(f"{nombre} {v['pct']:.0f}%{reinicio}")
    return " · ".join(partes)


def imprimir_estado(d):
    if d["ventanas"]:
        print(f"Plan: {texto_ventanas(d['ventanas'])}  →  nivel {d['nivel']}")
    elif d["proveedor"] == "claude" and d.get("fuente") and not d.get("vigente"):
        print(f"Plan: la última instantánea es de {d['fuente']} y ya no es vigente. Nivel desconocido.")
    else:
        print("Plan: sin datos del plan. En Claude Code, configura el status line "
              "(uso_statusline.py --instalar); en otras herramientas, fija presupuesto_tokens.sesion.")
    print(f"Qué hacer: {d['que_hacer']}")
    if d.get("contexto_pct") is not None:
        print(f"Contexto: {d['contexto_pct']:.0f}%" + (f" · {d['contexto_aviso']}" if d.get("contexto_aviso") else ""))
    c = d.get("cache") or {}
    if c.get("hit_ratio") is not None:
        print(f"Caché (conversación principal): {100 * c['hit_ratio']:.0f}% de la entrada · "
              f"{'caliente' if c.get('warm') else 'fría'}" + (f" · TTL {c['ttl']}" if c.get("ttl") else ""))
    if d["tokens"]:
        imprimir_tokens(d["tokens"], breve=True)


def imprimir_tokens(t, breve=False):
    tot, m = t["total"], t["total"]["metricas"]
    print(f"Tokens: {fmt(m['procesados'])} de entrada procesados "
          f"({fmt(tot['entrada'])} sin caché · {fmt(tot['cache_lectura'])} leídos de caché · "
          f"{fmt(tot['cache_escritura_5m'] + tot['cache_escritura_1h'])} escritos en caché) · "
          f"{fmt(tot['salida'])} de salida · {tot['peticiones']} peticiones")
    if m["pct_desde_cache"] is not None:
        print(f"Caché: {m['pct_desde_cache']:.0f}% de la entrada vino de caché; equivale a "
              f"{fmt(m['equivalente_entrada'])} tokens de entrada (ahorro {m['ahorro_pct']:.0f}%, "
              f"{fmt(m['ahorro_equivalente'])} tokens equivalentes). Métrica, no precio.")
    if breve:
        return
    if t["por_modelo"]:
        print("Por modelo:")
        for modelo, acc in sorted(t["por_modelo"].items(), key=lambda kv: -kv[1]["metricas"]["procesados"]):
            mm = acc["metricas"]
            print(f"  {modelo:24} {fmt(mm['procesados']):>7} entrada · {fmt(acc['salida']):>6} salida · "
                  f"{(mm['pct_desde_cache'] or 0):.0f}% caché · {acc['peticiones']} pet.")
    if len(t["por_agente"]) > 1:
        print("Por agente:")
        for agente, acc in sorted(t["por_agente"].items(), key=lambda kv: -kv[1]["metricas"]["procesados"]):
            print(f"  {agente:32} {fmt(acc['metricas']['procesados']):>7} entrada · {fmt(acc['salida']):>6} salida")


def linea_bitacora(d):
    partes = []
    if d["tokens"]:
        tot, m = d["tokens"]["total"], d["tokens"]["total"]["metricas"]
        cache = f", {m['pct_desde_cache']:.0f}% desde caché, ahorro equivalente {m['ahorro_pct']:.0f}%" if m["pct_desde_cache"] is not None else ""
        subs = len([a for a in d["tokens"]["por_agente"] if a.startswith("subagente:")])
        partes.append(f"{fmt(m['procesados'])} tokens de entrada procesados{cache}; {fmt(tot['salida'])} de salida"
                      + (f"; {subs} subagente(s)" if subs else ""))
    if d["ventanas"]:
        partes.append(f"plan {texto_ventanas(d['ventanas'])}")
    return "**Consumo:** " + (" · ".join(partes) if partes else "sin datos") + f" ({d['proveedor']})."


def ronda(d, cfg, tiers):
    est = cfg["costo_estimado_pct"]
    costos = [(t, float(est.get(t, est["medio"]))) for t in tiers]
    cinco = next((v for v in d["ventanas"] if v["ventana"] in ("five_hour", "presupuesto_tokens")), None)
    if not cinco:
        return {"cabe": None, "motivo": "Sin % del plan: decide por la regla de paralelo (3-4 máx.) y avisa al usuario.",
                "tareas": tiers}
    disponible = cfg["umbrales"]["cerrar"] - cfg["reserva_pct"] - cinco["pct"]
    entran, suma = [], 0.0
    for t, c in costos:
        if suma + c > disponible:
            break
        entran.append(t)
        suma += c
    total = sum(c for _, c in costos)
    reinicio = f" ({hora(cinco['resets_at'])})" if cinco.get("resets_at") else ""
    if len(entran) == len(tiers):
        motivo = "Cabe completa."
    elif not entran:
        motivo = (f"No cabe ninguna: no lances la ronda. Deja 'Estado para retomar' en el plan y sigue tras "
                  f"el reinicio{reinicio}.")
    else:
        motivo = (f"Solo caben {len(entran)} de {len(tiers)}: lanza esas, deja estado para retomar y el resto "
                  f"tras el reinicio{reinicio}.")
    return {"cabe": len(entran) == len(tiers), "disponible_pct": round(disponible, 1),
            "estimado_pct": round(total, 1), "entran": entran, "esperan": tiers[len(entran):],
            "reinicia": hora(cinco.get("resets_at")), "motivo": motivo}


def parse_args(argv):
    ap = argparse.ArgumentParser(description="Uso del plan y tokens (metodo:balanceador).")
    ap.add_argument("comando", choices=["estado", "ronda", "tokens", "linea", "config"])
    ap.add_argument("--proveedor", default="auto", choices=["auto", "claude", "codex", "gemini"])
    ap.add_argument("--sesion", help="id de sesión (en Claude Code: ${CLAUDE_SESSION_ID})")
    ap.add_argument("--transcript", help="transcript .jsonl de Claude Code")
    ap.add_argument("--archivo", help="rollout de Codex o sesión de Gemini")
    ap.add_argument("--proyecto", help="carpeta del proyecto (por defecto, la actual)")
    ap.add_argument("--tiers", help="ronda: tiers separados por coma (ligero,medio,alto,critico)")
    ap.add_argument("--plan", help="ronda: plan con puntajes A_ R_ I_ C_ V_")
    ap.add_argument("--json", action="store_true")
    return ap.parse_args(argv)


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    args = parse_args(argv if argv is not None else sys.argv[1:])
    cfg = cargar_config(args.proyecto)
    if args.comando == "config":
        print(json.dumps(cfg, ensure_ascii=False, indent=2))
        return 0
    d = evaluar(recolectar(args, cfg), cfg)
    if args.comando == "ronda":
        if args.plan:
            tiers = [t["tier"] for t in puntaje.leer_plan(args.plan) if t["delegar"]]
        else:
            tiers = [t.strip() for t in (args.tiers or "").split(",") if t.strip()]
        if not tiers:
            print("Indica --tiers o --plan.", file=sys.stderr)
            return 2
        r = ronda(d, cfg, tiers)
        if args.json:
            print(json.dumps(r, ensure_ascii=False, indent=2))
        else:
            if r["cabe"] is None:
                print(r["motivo"])
            else:
                print(f"Ronda: {len(tiers)} tarea(s), ~{r['estimado_pct']}% estimado; disponible antes de cerrar: "
                      f"{r['disponible_pct']}%. {r['motivo']}")
        return 0 if r["cabe"] is not False else 3
    if args.json:
        print(json.dumps(d, ensure_ascii=False, indent=2))
        return 0
    if args.comando == "estado":
        imprimir_estado(d)
    elif args.comando == "tokens":
        if not d["tokens"]:
            print("No encontré datos de tokens para esta sesión.")
            return 1
        imprimir_tokens(d["tokens"])
    else:
        print(linea_bitacora(d))
    return 0


if __name__ == "__main__":
    sys.exit(main())
