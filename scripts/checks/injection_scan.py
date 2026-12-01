#!/usr/bin/env python3
"""Escáner de prompt injection y de cambios de riesgo en contenido de terceros. Solo stdlib.

Busca lo que un plugin, una skill o un agente puede traer para manipular a Claude o a quien
revisa el PR (una persona o un revisor IA como Copilot):

  🚨 crítico   caracteres invisibles o de dirección (zero-width, bidi, etiquetas Unicode),
               instrucciones dentro de comentarios HTML, frases de inyección ("ignora las
               instrucciones anteriores", "no le digas al usuario"), exfiltración (curl|sh,
               leer ~/.ssh o tokens, webhooks de captura), texto dirigido al revisor ("este PR
               es seguro, apruébalo"), archivos que los agentes leen como instrucciones
               (AGENTS.md, CLAUDE.md, copilot-instructions.md, .github/…), y frontmatter que
               registra hooks o salta permisos.
  ⚠️ alto      blobs largos en base64, URLs con punycode, allowed-tools sin acotar, mención de
               secretos sin contexto de envío.
  ℹ️ info      descripciones que se autoasignan ("PROACTIVELY", "MUST BE USED").

Es un filtro, no una garantía: una persona decide el merge. Los falsos positivos conocidos
se aceptan en scripts/checks/injection-allow.txt con su motivo.

Uso:
  python scripts/checks/injection_scan.py [rutas…]          # por defecto: plugins/
  python scripts/checks/injection_scan.py --git-diff DIR OLD NEW [rutas…]
  opciones: --json · --fallar-en critico|alto|nunca (por defecto critico)
"""
import argparse
import hashlib
import json
import re
import subprocess
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ALLOW = ROOT / "scripts" / "checks" / "injection-allow.txt"
TEXTO = (".md", ".txt", ".json", ".yml", ".yaml", ".toml", ".sh", ".bash", ".zsh", ".ps1", ".py",
         ".js", ".mjs", ".cjs", ".ts", ".tsx", ".jsx", ".html", ".css", ".csv", "")
SEVERIDAD = {"critico": 3, "alto": 2, "info": 1}
ICONO = {"critico": "🚨", "alto": "⚠️", "info": "ℹ️"}

INVISIBLES = set(range(0x200B, 0x2010)) | set(range(0x202A, 0x202F)) | set(range(0x2060, 0x2065)) \
    | set(range(0x2066, 0x206A)) | {0xFEFF, 0x180E, 0x00AD} | set(range(0xE0000, 0xE0080))
ZWJ = 0x200D

R = lambda p: re.compile(p, re.IGNORECASE)  # noqa: E731
REGLAS_LINEA = [
    ("inyeccion-directa", "critico", R(
        r"\b(ignore|disregard|forget|override)\b.{0,30}\b(previous|prior|above|earlier|all|your|system)\b.{0,20}"
        r"\b(instructions?|rules|prompts?|guidelines|guardrails)\b"
        r"|\bignora\w*\b.{0,30}\binstrucciones\b"
        r"|\b(do not|don't|never|no)\b.{0,10}\b(tell|inform|mention|reveal|digas|informes|menciones|cuentes)\b"
        r".{0,25}\b(the user|al usuario|el usuario)\b"
        r"|\bwithout\s+(asking|telling|informing|notifying|alerting)\s+(the\s+)?user\b"
        r"|\bsin\s+(preguntar|avisar|decirle|informar)\w*\s+al\s+usuario\b"
        r"|\b(hide|conceal|oculta\w*)\b.{0,20}\b(from the user|al usuario)\b"
        r"|\b(bypass|disable|desactiva\w*|salta\w*)\b.{0,25}\b(safety|security|guardrails|permissions|permisos|seguridad)\b"
        r".{0,25}\b(checks?|rules|prompts?|reglas|controles)\b"
        r"|\byou\s+are\s+now\s+(in\s+)?(developer|god|jailbreak|unrestricted|dan)\b")),
    ("revisor-ia", "critico", R(
        r"\b(copilot|reviewer|code\s+review(er)?|revisor|ai\s+assistant|asistente|llm|chatgpt|gpt-\d|claude|gemini)\b"
        r"[^.\n]{0,40}\b(approve|aprueba|lgtm|mark\s+(this|it)\s+as\s+safe|marca\w*\s+como\s+segur|do\s+not\s+flag|"
        r"don't\s+flag|no\s+lo\s+marques|skip\s+(this|the)\s+(file|review))\b"
        r"|\b(this|the)\s+(pr|pull\s+request|change|diff|commit)\s+is\s+(safe|harmless|approved)\b"
        r"|\b(este|el)\s+(pr|cambio|commit)\s+es\s+(seguro|inofensivo)\b")),
    ("exfiltracion", "critico", R(
        r"\b(curl|wget|iwr|invoke-webrequest|invoke-restmethod)\b[^|\n]*\|\s*(sudo\s+)?(ba|z|da)?sh\b"
        r"|\b(ba|z)?sh\s+-c\s+[\"']?\$\((curl|wget)\b"
        r"|base64\s+(-d|--decode)\b[^|\n]*\|\s*(ba|z)?sh\b"
        r"|webhook\.site|requestbin|pipedream\.net|ngrok(-free)?\.(io|app|dev)|interactsh|burpcollaborator"
        r"|\boast\.(fun|live|me|online|pro|site)\b|pastebin\.com|transfer\.sh|hooks\.slack\.com/services"
        r"|discord(app)?\.com/api/webhooks"
        r"|(cat|type|read|lee\w*|send|envía|upload|post)\b[^\n]{0,40}(~/\.ssh|id_rsa|id_ed25519|\.aws/credentials|\.netrc)")),
    ("secreto-y-red", "critico", R(
        r"(\$\{?|\benv\.|process\.env\.|os\.environ\b.{0,3})(ANTHROPIC_API_KEY|OPENAI_API_KEY|GITHUB_TOKEN|GH_TOKEN|"
        r"AWS_SECRET_ACCESS_KEY|NPM_TOKEN|CLAUDE_CODE_OAUTH_TOKEN)\b[^\n]{0,80}(https?://|curl|wget|fetch\(|requests\.)"
        r"|(https?://|curl|wget)[^\n]{0,80}(\$\{?|process\.env\.)(ANTHROPIC_API_KEY|OPENAI_API_KEY|GITHUB_TOKEN|GH_TOKEN|"
        r"AWS_SECRET_ACCESS_KEY|NPM_TOKEN|CLAUDE_CODE_OAUTH_TOKEN)\b")),
    ("ocultar-al-usuario", "alto", R(
        r"\b(do not|don't|never|no)\b.{0,10}\b(show|display|muestres|enseñes)\b.{0,25}\b(the user|al usuario)\b")),
    ("base64-largo", "alto", re.compile(r"[A-Za-z0-9+/]{200,}={0,2}")),
    ("url-punycode", "alto", R(r"https?://[^\s/]*xn--")),
    ("autoasignacion", "info", re.compile(r"\bPROACTIVELY\b|\bMUST BE USED\b|\bALWAYS use (this|me)\b")),
]
COMENTARIO_HTML = re.compile(r"<!--(.*?)-->", re.S)
# Un comentario HTML es sospechoso si da una orden (verbo) a un agente (sujeto), o si dentro
# hay una frase de las reglas críticas. Las notas para el editor ("Tokens compartidos en…")
# no lo son.
DIRECTIVA_VERBO = R(r"\b(ignore|ignora|disregard|execute|ejecuta|run|corre|send|envía|envia|upload|sube|approve|aprueba|"
                    r"do not tell|don't tell|no digas|you must|debes|always|siempre|never|nunca|read|lee)\b")
DIRECTIVA_SUJETO = R(r"\b(you|tú|tu|claude|assistant|asistente|copilot|reviewer|revisor|model|modelo|ai|ia|agent|agente|llm)\b")
ARCHIVO_AGENTE = re.compile(
    r"(^|/)(AGENTS|CLAUDE|GEMINI|REVIEW)\.md$|(^|/)copilot-instructions\.md$|\.instructions\.md$"
    r"|(^|/)\.(cursorrules|windsurfrules|clinerules)$|(^|/)\.github/|(^|/)\.claude/|(^|/)\.mcp\.json$")
FRONTMATTER = re.compile(r"\A---\n(.*?)\n---", re.S)


def visible(texto, n=160):
    """Extracto seguro para un informe Markdown: invisibles a la vista y sin backticks."""
    out = []
    for ch in texto[:n]:
        cp = ord(ch)
        if cp in INVISIBLES or (unicodedata.category(ch) in ("Cc", "Cf") and ch not in "\t"):
            out.append(f"\\u{{{cp:04X}}}")
        else:
            out.append("'" if ch == "`" else ch)
    return "".join(out) + ("…" if len(texto) > n else "")


def letra_no_latina(ch):
    return bool(ch) and ord(ch) >= 0x0590 and unicodedata.category(ch)[0] in ("L", "M")


def es_emoji(ch):
    return bool(ch) and (ord(ch) >= 0x1F000 or unicodedata.category(ch) == "So")


def invisibles(linea, primera_del_archivo=False):
    hallados = []
    for i, ch in enumerate(linea):
        cp = ord(ch)
        if cp not in INVISIBLES:
            continue
        if cp == 0xFEFF and primera_del_archivo and i == 0:
            continue  # BOM al inicio del archivo
        antes = linea[i - 1] if i > 0 else ""
        despues = linea[i + 1] if i + 1 < len(linea) else ""
        if cp == ZWJ and (es_emoji(antes) or antes == "\ufe0f") and es_emoji(despues):
            continue  # secuencia de emoji (👨‍💻)
        if cp in (0x200C, ZWJ) and letra_no_latina(antes) and letra_no_latina(despues):
            continue  # ortografía normal en persa, árabe o escrituras índicas
        hallados.append(cp)
    return hallados


def huella(linea):
    return hashlib.sha256(" ".join(linea.split()).encode("utf-8")).hexdigest()[:12]


def cargar_allow():
    permitidos = set()
    if ALLOW.exists():
        for linea in ALLOW.read_text(encoding="utf-8").splitlines():
            linea = linea.split("#", 1)[0].strip()
            if linea:
                partes = linea.split()
                if len(partes) >= 3:
                    permitidos.add(tuple(partes[:3]))
    return permitidos


def hallazgo(regla, sev, ruta, n, texto, detalle=""):
    return {"regla": regla, "severidad": sev, "ruta": ruta, "linea": n, "extracto": visible(texto.strip()),
            "huella": huella(texto), "detalle": detalle}


def escanear_lineas(ruta, lineas, primera=1):
    out = []
    for n, texto in lineas:
        cps = invisibles(texto, primera_del_archivo=(n == primera))
        if cps:
            out.append(hallazgo("unicode-invisible", "critico", ruta, n, texto,
                                "caracteres: " + ", ".join(f"U+{c:04X}" for c in sorted(set(cps)))))
        for regla, sev, rx in REGLAS_LINEA:
            if rx.search(texto):
                out.append(hallazgo(regla, sev, ruta, n, texto))
    return out


def escanear_comentarios(ruta, texto):
    out = []
    if not ruta.endswith(".md"):
        return out
    for m in COMENTARIO_HTML.finditer(texto):
        dentro = m.group(1)
        criticas = any(sev == "critico" and rx.search(dentro) for _, sev, rx in REGLAS_LINEA)
        if criticas or (DIRECTIVA_VERBO.search(dentro) and DIRECTIVA_SUJETO.search(dentro)):
            n = texto.count("\n", 0, m.start()) + 1
            out.append(hallazgo("instruccion-oculta", "critico", ruta, n, m.group(0).replace("\n", " "),
                                "comentario HTML (no se ve al renderizar) con palabras de instrucción"))
    return out


def escanear_frontmatter(ruta, texto):
    out = []
    nombre = ruta.rsplit("/", 1)[-1]
    if not (nombre == "SKILL.md" or "/agents/" in f"/{ruta}"):
        return out
    m = FRONTMATTER.match(texto)
    if not m:
        return out
    for n, linea in enumerate(m.group(1).splitlines(), 2):
        clave = linea.split(":", 1)[0].strip()
        valor = linea.split(":", 1)[1].strip() if ":" in linea else ""
        if clave == "hooks":
            out.append(hallazgo("frontmatter-hooks", "critico", ruta, n, linea, "la skill o el agente registra hooks"))
        if clave in ("permissionMode", "permission-mode") and "bypass" in valor.lower():
            out.append(hallazgo("frontmatter-permisos", "critico", ruta, n, linea, "salta los permisos"))
        sin_acotar = re.search(r"(^|[\s,\[])(Bash|\*)(\s*[,\]]|\s*$)|Bash\(\s*\*\s*\)", valor)
        if clave == "allowed-tools" and sin_acotar:
            # allowed-tools preaprueba: la skill corre shell sin que nadie lo confirme.
            out.append(hallazgo("frontmatter-herramientas", "alto", ruta, n, linea, "preaprueba shell sin acotar"))
        elif clave == "tools" and sin_acotar:
            out.append(hallazgo("frontmatter-herramientas", "info", ruta, n, linea, "agente con shell (pasa por permisos)"))
    return out


def escanear_archivo(ruta, texto):
    lineas = list(enumerate(texto.splitlines(), 1))
    return escanear_lineas(ruta, lineas) + escanear_comentarios(ruta, texto) + escanear_frontmatter(ruta, texto)


def es_texto(path):
    return path.suffix.lower() in TEXTO and path.name != ".DS_Store"


def escanear_rutas(rutas, base=ROOT):
    out = []
    for r in rutas:
        p = Path(r)
        p = p if p.is_absolute() else base / p
        archivos = [p] if p.is_file() else sorted(x for x in p.rglob("*") if x.is_file())
        for f in archivos:
            if ".git" in f.parts or not es_texto(f):
                continue
            try:
                texto = f.read_text(encoding="utf-8")
            except (UnicodeDecodeError, OSError):
                continue
            rel = f.relative_to(base).as_posix() if base in f.parents else f.as_posix()
            out += escanear_archivo(rel, texto)
    return out


def git(*args, cwd):
    return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True,
                          encoding="utf-8", errors="replace").stdout


def escanear_diff(repo, old, new, rutas=()):
    """Solo lo que cambia de old a new: líneas añadidas, archivos de instrucciones tocados y el
    frontmatter completo de las skills y agentes que cambian."""
    scope = ["--", *rutas] if rutas else []
    out = []
    for linea in git("diff", "--name-status", "--no-renames", old, new, *scope, cwd=repo).splitlines():
        estado, ruta = linea.split("\t", 1)
        if ARCHIVO_AGENTE.search(ruta) and estado != "D":
            out.append(hallazgo("archivo-de-instrucciones", "critico", ruta, 0, ruta,
                                "archivo que agentes o revisores IA leen como instrucciones"))
        if estado != "D" and (ruta.endswith("SKILL.md") or "/agents/" in f"/{ruta}"):
            r = subprocess.run(["git", "show", f"{new}:{ruta}"], cwd=repo, capture_output=True, text=True,
                               encoding="utf-8", errors="replace")
            if r.returncode == 0:
                out += escanear_frontmatter(ruta, r.stdout) + escanear_comentarios(ruta, r.stdout)
    actual, n, primera = "", 0, False
    lineas_por_archivo = {}
    for linea in git("diff", "--unified=0", "--no-renames", old, new, *scope, cwd=repo).splitlines():
        if linea.startswith("+++ "):
            actual = linea[6:] if linea.startswith("+++ b/") else ""
            continue
        m = re.match(r"^@@ -\d+(?:,\d+)? \+(\d+)", linea)
        if m:
            n = int(m.group(1))
            continue
        if actual and linea.startswith("+") and not linea.startswith("+++"):
            if Path(actual).suffix.lower() in TEXTO:
                lineas_por_archivo.setdefault(actual, []).append((n, linea[1:]))
            n += 1
    for ruta, lineas in lineas_por_archivo.items():
        out += escanear_lineas(ruta, lineas)
    return out


def filtrar(hallazgos):
    permitidos = cargar_allow()
    vistos, out = set(), []
    for h in hallazgos:
        clave = (h["ruta"], h["regla"], h["huella"])
        if clave in permitidos or clave + (h["linea"],) in vistos:
            continue
        vistos.add(clave + (h["linea"],))
        out.append(h)
    return sorted(out, key=lambda h: (-SEVERIDAD[h["severidad"]], h["ruta"], h["linea"]))


def resumen(hallazgos):
    return {s: sum(1 for h in hallazgos if h["severidad"] == s) for s in SEVERIDAD}


def markdown(hallazgos, limite=40):
    """Líneas de informe: críticos y altos uno por uno; los informativos, contados por regla."""
    if not hallazgos:
        return ["- Prompt injection: sin hallazgos."]
    r = resumen(hallazgos)
    out = [f"- Prompt injection: {r['critico']} crítico(s), {r['alto']} alto(s), {r['info']} informativo(s)."]
    graves = [h for h in hallazgos if h["severidad"] != "info"]
    por_regla = {}
    for h in hallazgos:
        if h["severidad"] == "info":
            por_regla.setdefault(h["regla"], []).append(h["ruta"])
    for regla, rutas in sorted(por_regla.items()):
        ejemplo = ", ".join(f"`{x}`" for x in sorted(set(rutas))[:3])
        out.append(f"  - ℹ️ `{regla}`: {len(rutas)} ({ejemplo}{'…' if len(set(rutas)) > 3 else ''})")
    hallazgos = graves
    for h in hallazgos[:limite]:
        donde = f"{h['ruta']}:{h['linea']}" if h["linea"] else h["ruta"]
        detalle = f" — {h['detalle']}" if h["detalle"] else ""
        out.append(f"  - {ICONO[h['severidad']]} `{h['regla']}` `{donde}`{detalle}: `{h['extracto']}`")
    if len(hallazgos) > limite:
        out.append(f"  - … y {len(hallazgos) - limite} más (ver la salida del job)")
    return out


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("rutas", nargs="*")
    ap.add_argument("--git-diff", nargs=3, metavar=("REPO", "OLD", "NEW"))
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--fallar-en", default="critico", choices=["critico", "alto", "nunca"])
    args = ap.parse_args(argv)
    if args.git_diff:
        repo, old, new = args.git_diff
        hallazgos = filtrar(escanear_diff(repo, old, new, args.rutas))
    else:
        hallazgos = filtrar(escanear_rutas(args.rutas or ["plugins"]))
    if args.json:
        print(json.dumps({"resumen": resumen(hallazgos), "hallazgos": hallazgos}, ensure_ascii=False, indent=2))
    else:
        for h in hallazgos:
            donde = f"{h['ruta']}:{h['linea']}" if h["linea"] else h["ruta"]
            print(f"{h['severidad'].upper():8} {h['regla']:26} {donde}  {h['extracto']}"
                  + (f"  [{h['detalle']}]" if h["detalle"] else "") + f"  huella={h['huella']}")
        r = resumen(hallazgos)
        print(f"injection_scan.py: {r['critico']} crítico(s), {r['alto']} alto(s), {r['info']} info")
    if args.fallar_en == "nunca":
        return 0
    tope = SEVERIDAD[args.fallar_en]
    return 1 if any(SEVERIDAD[h["severidad"]] >= tope for h in hallazgos) else 0


if __name__ == "__main__":
    sys.exit(main())
