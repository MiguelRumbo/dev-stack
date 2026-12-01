#!/usr/bin/env python3
"""Empaqueta el stack para Codex, Gemini CLI o Antigravity a partir de marketplace.json.

Claude Code lee el marketplace directamente. Las otras herramientas usan otros manifiestos,
otros nombres y otro formato de agentes, así que este script genera sus paquetes en una
carpeta aparte (nada de esto se commitea) y, con --install, los instala.

Uso (desde cualquier carpeta):
  python scripts/build-harness.py codex|gemini|antigravity [opciones]

  --out DIR        carpeta de salida (por defecto ~/.dev-stack/<herramienta>)
  --only a,b       solo estos plugins (por defecto: el núcleo, ver CORE)
  --all            todos los plugins del marketplace
  --offline        solo plugins de este repo; no descarga terceros
  --install        además, instalar en la herramienta (ver docs/MULTI-AGENTE.md)

Por plugin:
  - Si el repo upstream ya trae soporte nativo para la herramienta (superpowers, ponytail…),
    no se reempaqueta: se instala desde su repo, fijado al mismo sha que en el marketplace
    cuando la herramienta lo permite.
  - Si no, se arma un paquete con sus skills y agentes convertidos al formato de la
    herramienta. No se copian hooks: son de Claude Code.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MARKETPLACE = ROOT / ".claude-plugin" / "marketplace.json"
CORE = ["metodo", "superpowers", "ponytail"]
TARGETS = ("codex", "gemini", "antigravity")
NATIVE_MANIFEST = {
    "codex": ".codex-plugin/plugin.json",
    "gemini": "gemini-extension.json",
    "antigravity": ".antigravity-plugin/plugin.json",
}
# Plugins cuyas skills y agentes se renombran a <plugin>-<nombre> en Gemini y Antigravity, que
# no ponen prefijo de plugin: sin esto `metodo:init` sería `init` y chocaría con otras.
PREFIXED = {"metodo"}
# Tier del balanceador según el modelo del agente en Claude Code.
EFFORT_BY_MODEL = {"haiku": "low", "sonnet": "medium", "opus": "high", "fable": "xhigh"}
ANTIGRAVITY_MODEL = {"haiku": "flash_lite", "sonnet": "flash", "opus": "pro", "fable": "pro"}
REF = re.compile(r"\bmetodo:([a-z][a-z0-9-]*)")


def run(*cmd, cwd=None, check=True):
    return subprocess.run(cmd, cwd=cwd, check=check, capture_output=True, text=True,
                          encoding="utf-8", errors="replace")


# ---------- lectura ----------

def split_frontmatter(text):
    """(dict, cuerpo). YAML mínimo: `clave: valor`, listas `- x`, bloques `>`."""
    if not text.startswith("---"):
        return {}, text
    end = text.find("\n---", 3)
    if end == -1:
        return {}, text
    fm, key = {}, None
    for line in text[3:end].splitlines():
        m = re.match(r"^([A-Za-z0-9_-]+):\s*(.*)$", line)
        if m:
            key, value = m.group(1), m.group(2).strip()
            fm[key] = "" if value in (">", "|", ">-", "|-") else value.strip("'\"")
        elif key and re.match(r"^\s+-\s+", line):
            if not isinstance(fm[key], list):
                fm[key] = []
            fm[key].append(line.split("-", 1)[1].strip().strip("'\""))
        elif key and line.startswith((" ", "\t")) and isinstance(fm[key], str):
            fm[key] = (fm[key] + " " + line.strip()).strip()
    return fm, text[end + 4:].lstrip("\n")


def fetch(repo_url, sha, dest):
    if (dest / ".git").exists() and run("git", "rev-parse", "HEAD", cwd=dest, check=False).stdout.strip() == sha:
        return
    shutil.rmtree(dest, ignore_errors=True)
    dest.mkdir(parents=True)
    run("git", "init", "-q", cwd=dest)
    run("git", "config", "core.autocrlf", "false", cwd=dest)
    run("git", "fetch", "-q", "--depth=1", repo_url, sha, cwd=dest)
    run("git", "-c", "advice.detachedHead=false", "checkout", "-q", "FETCH_HEAD", cwd=dest)


def resolve(entry, cache, offline):
    """Devuelve (carpeta del plugin, info de origen) o (None, motivo)."""
    src = entry["source"]
    if isinstance(src, str):
        return (ROOT / src).resolve(), {"local": True}
    if offline:
        return None, "tercero (--offline)"
    spec = src.get("repo") or src.get("url")
    url = spec if "://" in spec else f"https://github.com/{spec}"
    sha = src["sha"]
    repo_dir = cache / entry["name"]
    fetch(url, sha, repo_dir)
    plugin_dir = repo_dir / src["path"] if src.get("path") else repo_dir
    return plugin_dir, {"local": False, "url": url, "repo": spec, "sha": sha, "path": src.get("path", "")}


def skill_dirs(plugin_dir, entry):
    """Igual que Claude Code: `skills/` más lo que declaren plugin.json y la entrada."""
    refs = ["./skills/"]
    manifest = plugin_dir / ".claude-plugin" / "plugin.json"
    if manifest.exists():
        declared = json.loads(manifest.read_text(encoding="utf-8")).get("skills") or []
        refs += [declared] if isinstance(declared, str) else declared
    refs += entry.get("skills") or []
    dirs = []
    for ref in dict.fromkeys(refs):
        base = (plugin_dir / ref).resolve()
        if (base / "SKILL.md").exists():
            dirs.append(base)
        elif base.is_dir():
            dirs += sorted(d for d in base.iterdir() if (d / "SKILL.md").exists())
    return list(dict.fromkeys(dirs))


def version_of(plugin_dir, entry, sha=""):
    for manifest in (".claude-plugin/plugin.json", "plugin.json"):
        p = plugin_dir / manifest
        if p.exists():
            try:
                v = json.loads(p.read_text(encoding="utf-8")).get("version")
                if v:
                    return v
            except ValueError:
                pass
    # Sin versión upstream (c4-skills): el sha fijado, para que cada pin sea una versión.
    return entry.get("version") or (f"0.0.0-{sha[:7]}" if sha else "0.0.0")


# ---------- conversión ----------

def rename(plugin, name, target, agent=False):
    """Skills: prefijo solo donde la herramienta no namespacea (Gemini, Antigravity).
    Agentes: prefijo en todas, porque comparten carpeta con los agentes del usuario."""
    if plugin not in PREFIXED or (target == "codex" and not agent):
        return name
    return f"{plugin}-{name}"


def rewrite(text, plugin, target, agents=()):
    """`metodo:x` → `metodo-x` donde x se renombró (todas en Gemini/Antigravity; en Codex solo
    los agentes, porque sus skills sí llevan `metodo:`)."""
    if plugin not in PREFIXED:
        return text
    text = text.replace("ecc-agents:", "")  # fuera de Claude Code esos agentes no llevan prefijo
    if target != "codex":
        return REF.sub(r"metodo-\1", text)
    return REF.sub(lambda m: f"metodo-{m.group(1)}" if m.group(1) in agents else m.group(0), text)


SKILL_DIR_HINT = "<carpeta de esta skill>"


def outside_claude(text):
    """Variables que solo sustituye Claude Code: fuera de él, la carpeta de la skill se
    nombra en texto y el id de sesión sobra (uso.py toma la sesión más reciente)."""
    text = re.sub(r'\s*--sesion "\$\{CLAUDE_SESSION_ID\}"', "", text)
    return text.replace("${CLAUDE_SKILL_DIR}", SKILL_DIR_HINT)


def copy_skill(src, dest_root, plugin, target, agents):
    name = rename(plugin, src.name, target)
    dest = dest_root / name
    shutil.copytree(src, dest, ignore=shutil.ignore_patterns(".git", "__pycache__"))
    # SKILL.md y sus referencias: todas pueden nombrar `metodo:<x>` o variables de Claude Code.
    for md in sorted(dest.rglob("*.md")):
        text = md.read_text(encoding="utf-8")
        if md == dest / "SKILL.md" and name != src.name:
            text = re.sub(r"^name:\s*.*$", f"name: {name}", text, count=1, flags=re.M)
        md.write_text(outside_claude(rewrite(text, plugin, target, agents)), encoding="utf-8", newline="\n")
    return name


def skills_note(fm, plugin, target):
    skills = fm.get("skills") or []
    if isinstance(skills, str):
        skills = [skills]
    if not skills:
        return ""
    names = [rewrite(s, plugin, target) if s.startswith("metodo:") else
             (s.split(":", 1)[1] if target != "codex" and ":" in s else s) for s in skills]
    return ("Antes de empezar, carga estas skills si están instaladas: "
            + ", ".join(f"`{n}`" for n in names) + ".\n\n")


def tools_note(fm):
    denied = fm.get("disallowedTools", "")
    if "Edit" in denied and "Write" in denied:
        return "Eres de solo lectura: no edites ni crees archivos aunque tengas la herramienta.\n\n"
    return ""


def convert_agent(path, plugin, target, agents):
    """Devuelve (nombre del archivo, contenido) en el formato de la herramienta."""
    fm, body = split_frontmatter(path.read_text(encoding="utf-8"))
    name = rename(plugin, fm.get("name", path.stem), target, agent=True)
    model = fm.get("model", "inherit")
    body = rewrite(tools_note(fm) + skills_note(fm, plugin, target) + body, plugin, target, agents)
    desc = rewrite(fm.get("description", ""), plugin, target, agents)
    if target == "codex":
        effort = fm.get("effort") or EFFORT_BY_MODEL.get(model, "medium")
        toml = (f"name = {json.dumps(name)}\n"
                f"description = {json.dumps(desc, ensure_ascii=False)}\n"
                f"model_reasoning_effort = {json.dumps(effort)}\n"
                f"developer_instructions = {json.dumps(body, ensure_ascii=False)}\n")
        return f"{name}.toml", toml
    head = ["---", f"name: {name}", f"description: {json.dumps(desc, ensure_ascii=False)}"]
    if target == "gemini":
        head.append("kind: local")
    else:
        head.append(f"model: {ANTIGRAVITY_MODEL.get(model, 'inherit')}")
    return f"{name}.md", "\n".join(head + ["---", "", body])


def context_text(plugin_dir, plugin, target, agents):
    ctx = plugin_dir / "hooks" / "contexto.txt"
    if not ctx.exists():
        return ""
    text = ctx.read_text(encoding="utf-8").strip()
    tools = f"skills/{rename(plugin, 'balanceador', target)}/HERRAMIENTAS.md"
    extra = ("\nEn esta herramienta no corren los hooks de metodo: al terminar una tarea, revisa tú "
             "que docs/BITACORA.md y docs/modulos/ esten al dia; al empezar, lee las lecciones activas "
             "de docs/LECCIONES.md.\n"
             f"En las skills, {SKILL_DIR_HINT} es la carpeta donde esta su SKILL.md (ahi viven scripts/ y references/).\n"
             f"Como se lanzan subagentes y que nombre tiene cada skill aqui: {tools}.")
    return rewrite(f"# dev-stack: metodo\n\n{text}\n{extra}\n", plugin, target, agents)


# ---------- paquetes ----------

def build_package(target, plugin_dir, entry, out, repo_root, sha=""):
    name = entry["name"]
    pkg = out / ("extensions" if target == "gemini" else "plugins") / name
    shutil.rmtree(pkg, ignore_errors=True)
    pkg.mkdir(parents=True)
    agent_files = sorted(plugin_dir.glob("agents/*.md"))
    agent_names = {split_frontmatter(a.read_text(encoding="utf-8"))[0].get("name", a.stem) for a in agent_files}
    skills = [copy_skill(d, pkg / "skills", name, target, agent_names) for d in skill_dirs(plugin_dir, entry)]
    agents = []
    for agent in agent_files:
        fname, content = convert_agent(agent, name, target, agent_names)
        dest = (out / "agents") if target == "codex" else (pkg / "agents")
        dest.mkdir(parents=True, exist_ok=True)
        (dest / fname).write_text(content, encoding="utf-8", newline="\n")
        agents.append(fname.rsplit(".", 1)[0])
    for extra in ("templates", "LICENSE", "LICENSE.txt", "NOTICE"):
        s = plugin_dir / extra
        if s.is_dir():
            shutil.copytree(s, pkg / extra)
        elif s.exists():
            shutil.copy2(s, pkg / extra)
    if not (pkg / "LICENSE").exists() and (repo_root / "LICENSE").exists():
        shutil.copy2(repo_root / "LICENSE", pkg / "LICENSE")

    desc = entry.get("description", "")[:300]
    version = version_of(plugin_dir, entry, sha)
    ctx = context_text(plugin_dir, name, target, agent_names)
    if target == "codex":
        manifest = {"name": name, "version": version, "description": desc, "skills": "./skills/"}
        (pkg / ".codex-plugin").mkdir()
        (pkg / ".codex-plugin" / "plugin.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    elif target == "gemini":
        manifest = {"name": name, "version": version, "description": desc}
        if ctx:
            (pkg / "GEMINI.md").write_text(ctx, encoding="utf-8", newline="\n")
            manifest["contextFileName"] = "GEMINI.md"
        (pkg / "gemini-extension.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    else:
        manifest = {"name": name, "version": version, "description": desc}
        if ctx:
            (pkg / "rules").mkdir()
            (pkg / "rules" / "AGENTS.md").write_text(ctx, encoding="utf-8", newline="\n")
        (pkg / "plugin.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return {"name": name, "kind": "paquete", "dir": str(pkg), "skills": skills, "agents": agents}


def native_item(entry, info, plugin_dir):
    # `dir` es la copia ya descargada en el sha fijado: Gemini y Antigravity instalan desde ahí,
    # así el pin se respeta (agy no admite sha al instalar desde una URL).
    return {"name": entry["name"], "kind": "nativo", "url": info["url"], "sha": info["sha"],
            "path": info["path"], "dir": str(plugin_dir)}


def is_native(target, plugin_dir, info):
    if info["local"] or not (plugin_dir / NATIVE_MANIFEST[target]).exists():
        return False
    # Gemini y Antigravity instalan un repo entero, no una subcarpeta: esas se empaquetan.
    return target == "codex" or not info["path"]


def codex_marketplace(out, items):
    plugins = []
    for it in items:
        if it["kind"] == "paquete" and not it["skills"]:
            continue  # solo agentes: van a ~/.codex/agents, un plugin vacío no aporta nada
        if it["kind"] == "paquete":
            source = {"source": "local", "path": f"./plugins/{it['name']}"}
        elif it["path"]:
            source = {"source": "git-subdir", "url": it["url"], "path": it["path"], "sha": it["sha"]}
        else:
            source = {"source": "url", "url": it["url"], "sha": it["sha"]}
        plugins.append({"name": it["name"], "source": source,
                        "policy": {"installation": "AVAILABLE", "authentication": "ON_INSTALL"},
                        "category": "Developer Tools"})
    market = {"name": "dev-stack", "interface": {"displayName": "dev-stack"}, "plugins": plugins}
    (out / ".agents" / "plugins").mkdir(parents=True, exist_ok=True)
    (out / ".agents" / "plugins" / "marketplace.json").write_text(
        json.dumps(market, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


# ---------- instalación ----------

def tool(cmd):
    path = shutil.which(cmd)
    if not path:
        sys.exit(f"No encuentro `{cmd}` en el PATH. Instala la herramienta o usa el paquete en la carpeta de salida a mano.")
    return path


def install(target, out, items):
    def sh(*cmd, check=True):
        print("  $ " + " ".join(cmd))
        r = subprocess.run(cmd, text=True)
        if check and r.returncode != 0:
            sys.exit(f"Falló: {' '.join(cmd)}")
        return r.returncode

    if target == "codex":
        codex = tool("codex")
        agents_dir = Path(os.environ.get("CODEX_HOME", Path.home() / ".codex")) / "agents"
        agents_dir.mkdir(parents=True, exist_ok=True)
        for f in sorted((out / "agents").glob("*.toml")) if (out / "agents").exists() else []:
            shutil.copy2(f, agents_dir / f.name)
            print(f"  agente → {agents_dir / f.name}")
        sh(codex, "plugin", "marketplace", "remove", "dev-stack", check=False)
        sh(codex, "plugin", "marketplace", "add", str(out))
        for it in items:
            if it["kind"] == "nativo" or it["skills"]:
                sh(codex, "plugin", "add", f"{it['name']}@dev-stack")
    elif target == "gemini":
        gemini = tool("gemini")
        for it in items:
            sh(gemini, "extensions", "uninstall", it["name"], check=False)
            sh(gemini, "extensions", "install", it["dir"], "--consent")
    else:
        agy = tool("agy")
        for it in items:
            sh(agy, "plugin", "install", it["dir"])


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("target", choices=TARGETS)
    ap.add_argument("--out")
    ap.add_argument("--only")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--offline", action="store_true")
    ap.add_argument("--install", action="store_true")
    args = ap.parse_args()

    out = Path(args.out).expanduser().resolve() if args.out else Path.home() / ".dev-stack" / args.target
    market = json.loads(MARKETPLACE.read_text(encoding="utf-8"))
    entries = {p["name"]: p for p in market["plugins"]}
    wanted = list(entries) if args.all else (args.only.split(",") if args.only else CORE)
    unknown = [w for w in wanted if w not in entries]
    if unknown:
        sys.exit(f"No están en el marketplace: {', '.join(unknown)}")

    for sub in ("plugins", "extensions", "agents", ".agents"):
        shutil.rmtree(out / sub, ignore_errors=True)
    out.mkdir(parents=True, exist_ok=True)
    cache = out / ".cache"
    items, skipped = [], []
    for name in wanted:
        entry = dict(entries[name])
        plugin_dir, info = resolve(entry, cache, args.offline)
        if plugin_dir is None:
            skipped.append(f"{name}: {info}")
            continue
        if is_native(args.target, plugin_dir, info):
            items.append(native_item(entry, info, plugin_dir))
            continue
        repo_root = plugin_dir if info["local"] else cache / name
        items.append(build_package(args.target, plugin_dir, entry, out, repo_root, info.get("sha", "")))

    if args.target == "codex":
        codex_marketplace(out, items)
    (out / "build.json").write_text(json.dumps({"target": args.target, "items": items, "skipped": skipped},
                                               ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(f"{args.target}: {out}")
    for it in items:
        if it["kind"] == "paquete":
            print(f"  paquete  {it['name']:16} {len(it['skills'])} skills, {len(it['agents'])} agentes")
        else:
            print(f"  nativo   {it['name']:16} {it['url']} @ {it['sha'][:12]}")
    for s in skipped:
        print(f"  omitido  {s}")
    if args.install:
        install(args.target, out, items)
    return 0


if __name__ == "__main__":
    sys.exit(main())
