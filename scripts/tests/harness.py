#!/usr/bin/env python3
"""Pruebas de scripts/build-harness.py sin red: empaqueta los plugins de este repo para Codex,
Gemini CLI y Antigravity y revisa lo que cada herramienta exige. Uso: python scripts/tests/harness.py

Si `gemini` está en el PATH, también corre `gemini extensions validate` sobre cada extensión.
"""
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LOCAL = ["metodo", "frontend-design", "emil-design-eng", "ecc-agents"]
results = []


def check(name, cond):
    results.append(bool(cond))
    print(f"  {'ok   ' if cond else 'FALLO'} {name}")


def build(target, out):
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "build-harness.py"), target,
                        "--offline", "--only", ",".join(LOCAL), "--out", str(out)],
                       capture_output=True, text=True, encoding="utf-8")
    check(f"{target}: build termina sin error", r.returncode == 0)
    if r.returncode:
        print(r.stdout, r.stderr)
    return json.loads((out / "build.json").read_text(encoding="utf-8")) if r.returncode == 0 else {"items": []}


def frontmatter(path):
    text = path.read_text(encoding="utf-8")
    m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    return dict(re.findall(r"^([A-Za-z_]+):\s*(.*)$", m.group(1), re.M)) if m else None


def no_claude_refs(paths):
    bad = [str(p) for p in paths if re.search(r"\bmetodo:[a-z]|ecc-agents:", p.read_text(encoding="utf-8"))]
    return bad


def claude_vars(paths):
    """Archivos con ${CLAUDE_SKILL_DIR} o --sesion ${CLAUDE_SESSION_ID}: solo Claude Code los sustituye."""
    return [str(p) for p in paths
            if re.search(r"\$\{CLAUDE_SKILL_DIR\}|--sesion \"\$\{CLAUDE_SESSION_ID\}\"", p.read_text(encoding="utf-8"))]


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    tmp = Path(tempfile.mkdtemp())
    try:
        print("codex")
        out = tmp / "codex"
        b = build("codex", out)
        market = json.loads((out / ".agents/plugins/marketplace.json").read_text(encoding="utf-8"))
        names = [p["name"] for p in market["plugins"]]
        check("marketplace sin plugins vacíos (ecc-agents solo aporta agentes)", "ecc-agents" not in names and "metodo" in names)
        check("cada entrada lleva policy y category", all("policy" in p and "category" in p for p in market["plugins"]))
        manifest = json.loads((out / "plugins/metodo/.codex-plugin/plugin.json").read_text(encoding="utf-8"))
        check("metodo: .codex-plugin/plugin.json con version", manifest.get("version") and manifest.get("skills") == "./skills/")
        check("metodo: skills con su nombre (Codex las namespacea)", (out / "plugins/metodo/skills/balanceador/SKILL.md").exists())
        tomls = sorted((out / "agents").glob("*.toml"))
        check("agentes TOML: 6 de metodo + 11 de ecc-agents", len(tomls) == 17)
        if sys.version_info >= (3, 11):
            import tomllib
            parsed = [tomllib.loads(t.read_text(encoding="utf-8")) for t in tomls]
            check("TOML válido con name, description y developer_instructions",
                  all({"name", "description", "developer_instructions", "model_reasoning_effort"} <= set(d) for d in parsed))
            effort = {d["name"]: d["model_reasoning_effort"] for d in parsed}
            check("esfuerzo del tier: explorador low, auditor high", effort.get("metodo-explorador") == "low" and effort.get("metodo-auditor-seguridad") == "high")
        body = (out / "agents/metodo-revisor.toml").read_text(encoding="utf-8")
        check("Codex: agentes de metodo con prefijo y sin 'ecc-agents:'", "metodo-revisor" in body and "ecc-agents:" not in body)
        check("Codex: no se copian hooks", not list(out.glob("plugins/*/hooks")))
        uso = out / "plugins/metodo/skills/balanceador"
        check("Codex: scripts/ y references/ de las skills viajan con ellas",
              (uso / "scripts/uso.py").exists() and (out / "plugins/metodo/skills/seguridad/references/ia.md").exists())
        check("Codex: sin ${CLAUDE_SKILL_DIR} ni --sesion ${CLAUDE_SESSION_ID} en las skills",
              not claude_vars(out.glob("plugins/metodo/skills/**/*.md")))
        check("Codex: plantillas de lecciones y uso para metodo:init",
              (out / "plugins/metodo/templates/docs/LECCIONES.md").exists() and (out / "plugins/metodo/templates/metodo/uso.json").exists())

        for target, base in (("gemini", "extensions"), ("antigravity", "plugins")):
            print(target)
            out = tmp / target
            build(target, out)
            pkg = out / base / "metodo"
            skills = sorted(p.name for p in (pkg / "skills").iterdir())
            check("skills de metodo con prefijo metodo-", skills and all(s.startswith("metodo-") for s in skills))
            fms = [frontmatter(p / "SKILL.md") for p in (pkg / "skills").iterdir()]
            check("name del SKILL.md igual a la carpeta", all(fm and fm.get("name") == d for fm, d in zip(fms, [p.name for p in (pkg / "skills").iterdir()])))
            texts = list(pkg.glob("skills/**/*.md")) + list(pkg.glob("agents/*.md"))
            check("sin referencias metodo:<x> ni ecc-agents: en skills, referencias y agentes", not no_claude_refs(texts))
            check("sin variables de Claude Code en las skills", not claude_vars(pkg.glob("skills/**/*.md")))
            agents = sorted(pkg.glob("agents/*.md"))
            names_ok = all(re.fullmatch(r"[a-z0-9_-]+", frontmatter(a)["name"]) for a in agents)
            check("agentes: 6, con name en minúsculas y guiones", len(agents) == 6 and names_ok)
            check("no se copian hooks", not (pkg / "hooks").exists() and not (pkg / "hooks.json").exists())
            check("templates/ incluidas (para metodo-init)", (pkg / "templates/AGENTS.md").exists())
            if target == "gemini":
                manifest = json.loads((pkg / "gemini-extension.json").read_text(encoding="utf-8"))
                check("gemini-extension.json con contextFileName GEMINI.md", manifest.get("contextFileName") == "GEMINI.md" and (pkg / "GEMINI.md").exists())
                check("agentes sin model ni tools de Claude", all("model" not in frontmatter(a) and "tools" not in frontmatter(a) for a in agents))
                gemini = shutil.which("gemini")
                if gemini:
                    for ext in sorted((out / "extensions").iterdir()):
                        r = subprocess.run([gemini, "extensions", "validate", str(ext)], capture_output=True, text=True)
                        check(f"gemini extensions validate {ext.name}", r.returncode == 0)
            else:
                manifest = json.loads((pkg / "plugin.json").read_text(encoding="utf-8"))
                allowed = {"$schema", "name", "displayName", "description", "version", "logo", "suggestedPrompts",
                           "author", "homepage", "repository", "license", "keywords", "skills", "disabled", "extensions"}
                check("plugin.json solo con campos del esquema de Antigravity", set(manifest) <= allowed)
                check("contexto del método en rules/AGENTS.md", (pkg / "rules/AGENTS.md").exists())
                models = {frontmatter(a).get("model") for a in agents}
                check("modelos de Antigravity (flash_lite, flash, pro)", models <= {"flash_lite", "flash", "pro", "inherit"})
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    fails = results.count(False)
    print(f"harness.py: {results.count(True)} ok, {fails} fallo(s)")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
