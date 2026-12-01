#!/usr/bin/env python3
"""Validación estructural del marketplace. Solo stdlib. Sale con 1 si hay errores.

Comprueba: JSON válido, manifiestos, fuentes externas fijadas a sha, skills con frontmatter
correcto, rutas de hooks y plantillas, referencias metodo:<skill>, y que las skills y
plantillas no lleven nombres personales escritos a mano.

También lo que claude.ai rechaza al sincronizar el marketplace aunque Claude Code lo tolere:
campos de plugin.json o de hooks que no reconoce, y entradas que hacen de manifiesto sin
"strict": false.
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SHA = re.compile(r"^[0-9a-f]{40}$")
SEMVER = re.compile(r"^\d+\.\d+\.\d+$")
# Campos de plugin.json según https://code.claude.com/docs/en/plugins/manifest-reference.
# Uno que no esté aquí lo descarta claude.ai con un aviso. Si se documenta uno nuevo, añádelo.
MANIFEST_FIELDS = {
    "$schema", "name", "displayName", "version", "description", "author", "homepage",
    "repository", "license", "keywords", "metadata", "defaultEnabled", "dependencies",
    "settings", "userConfig", "channels", "skills", "commands", "agents", "hooks",
    "mcpServers", "lspServers", "outputStyles", "workflows", "experimental",
}
# Campos de una entrada del marketplace que la convierten en manifiesto del plugin.
COMPONENT_FIELDS = {"commands", "agents", "skills", "hooks", "outputStyles", "themes",
                    "mcpServers", "lspServers"}
# Campos de un hook "type": "command" según https://code.claude.com/docs/en/hooks.
COMMAND_HOOK_FIELDS = {"type", "command", "args", "async", "asyncRewake", "shell", "onFailure",
                       "if", "timeout", "statusMessage", "once"}
errors = []
warnings = []


def err(msg):
    errors.append(msg)


def rel(p):
    return p.relative_to(ROOT).as_posix()


def load_json(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        err(f"{rel(path)}: JSON inválido ({e})")
        return None


def frontmatter(text):
    if not text.startswith("---"):
        return None
    end = text.find("\n---", 3)
    if end == -1:
        return None
    fields, key = {}, None
    for line in text[3:end].splitlines():
        m = re.match(r"^([A-Za-z0-9_-]+):\s*(.*)$", line)
        if m:
            key = m.group(1)
            value = m.group(2).strip()
            fields[key] = "" if value in (">", "|", ">-", "|-") else value
        elif key and line.startswith((" ", "\t")):
            fields[key] = (fields[key] + " " + line.strip()).strip()
    return fields


AGENT_MODELS = {"sonnet", "opus", "haiku", "fable", "inherit"}
AGENT_EFFORTS = {"low", "medium", "high", "xhigh", "max"}


def check_agents(plugin_dir):
    """Frontmatter de agents/*.md según https://code.claude.com/docs/en/sub-agents."""
    names = set()
    for agent_md in sorted(plugin_dir.glob("agents/*.md")):
        fm = frontmatter(agent_md.read_text(encoding="utf-8"))
        if fm is None:
            err(f"{rel(agent_md)}: falta frontmatter YAML")
            continue
        name = fm.get("name", "")
        if name != agent_md.stem:
            err(f"{rel(agent_md)}: name '{name}' no coincide con el archivo '{agent_md.stem}'")
        if ":" in name:
            err(f"{rel(agent_md)}: name no puede llevar ':'")
        if not fm.get("description"):
            err(f"{rel(agent_md)}: falta description")
        model = fm.get("model", "inherit")
        if model not in AGENT_MODELS and not model.startswith("claude-"):
            err(f"{rel(agent_md)}: model '{model}' no es {', '.join(sorted(AGENT_MODELS))} ni un id claude-*")
        if "effort" in fm and fm["effort"] not in AGENT_EFFORTS:
            err(f"{rel(agent_md)}: effort '{fm['effort']}' no es {', '.join(sorted(AGENT_EFFORTS))}")
        names.add(name)
    return names


def check_skills(plugin_dir):
    names = set()
    for skill_md in sorted(plugin_dir.glob("skills/*/SKILL.md")):
        fm = frontmatter(skill_md.read_text(encoding="utf-8"))
        folder = skill_md.parent.name
        if fm is None:
            err(f"{rel(skill_md)}: falta frontmatter YAML")
            continue
        if fm.get("name") != folder:
            err(f"{rel(skill_md)}: name '{fm.get('name')}' no coincide con la carpeta '{folder}'")
        desc = fm.get("description", "")
        if not desc:
            err(f"{rel(skill_md)}: falta description")
        elif len(desc) > 1024:
            err(f"{rel(skill_md)}: description de {len(desc)} caracteres (máximo 1024)")
        names.add(folder)
    return names


def check_hooks(plugin_dir, manifest):
    hooks_ref = manifest.get("hooks")
    if not hooks_ref:
        return
    hooks_file = (plugin_dir / hooks_ref).resolve()
    data = load_json(hooks_file) if hooks_file.exists() else None
    if data is None:
        if not hooks_file.exists():
            err(f"{rel(plugin_dir)}: hooks apunta a {hooks_ref}, que no existe")
        return
    for event, groups in data.get("hooks", {}).items():
        for group in groups:
            for hook in group.get("hooks", []):
                if hook.get("type") == "command":
                    for key in sorted(set(hook) - COMMAND_HOOK_FIELDS):
                        err(f"{rel(hooks_file)}: {event} usa el campo '{key}', que Claude Code "
                            "no reconoce (claude.ai lo descarta con un aviso)")
                for ref in re.findall(r"\$\{CLAUDE_PLUGIN_ROOT\}/([^\"'\s]+)", hook.get("command", "")):
                    if not (plugin_dir / ref).exists():
                        err(f"{rel(hooks_file)}: {event} usa {ref}, que no existe")


SKILL_MAX_LINES = 500  # recomendación de https://code.claude.com/docs/en/skills (supporting files)
SCRIPT_REF = re.compile(r"\$\{CLAUDE_SKILL_DIR\}/((?:scripts|references)/[A-Za-z0-9_./-]+)")
LINK_REF = re.compile(r"\]\(((?:scripts|references)/[A-Za-z0-9_./-]+)\)")


def check_skill_files(plugin_dir):
    """Skills propias: SKILL.md corto, cada script o referencia nombrada existe, y los .py
    se pueden leer con Python 3.8 (lo que exige ci.sh)."""
    import ast
    for skill_dir in sorted(d for d in plugin_dir.glob("skills/*") if d.is_dir()):
        skill_md = skill_dir / "SKILL.md"
        if not skill_md.exists():
            continue
        lines = skill_md.read_text(encoding="utf-8").count("\n")
        if lines > SKILL_MAX_LINES:
            err(f"{rel(skill_md)}: {lines} líneas; pasa lo de consulta a references/ (máximo {SKILL_MAX_LINES})")
        for md in sorted(skill_dir.rglob("*.md")):
            text = md.read_text(encoding="utf-8")
            for ref in set(SCRIPT_REF.findall(text)) | set(LINK_REF.findall(text)):
                if not (skill_dir / ref).exists():
                    err(f"{rel(md)}: nombra {ref}, que no existe en {rel(skill_dir)}")
        for py in sorted(skill_dir.rglob("*.py")):
            try:
                ast.parse(py.read_text(encoding="utf-8"), filename=str(py), feature_version=(3, 8))
            except SyntaxError as e:
                err(f"{rel(py)}:{e.lineno}: no es Python 3.8 válido ({e.msg})")


EVAL_PROMPT_FIELDS = {"schema_version", "name", "description", "tags", "plugins", "runs", "expected_outcome",
                      "model", "max_turns", "timeout_seconds", "allowed_tools", "disallowed_tools",
                      "append_system_prompt", "env"}
EVAL_GRADERS = {"regex": "pattern", "tool_used": "tool", "tool_order": "before", "file_exists": "path",
                "llm": None, "baseline": "baseline_file"}


def check_evals(plugin_dir):
    """Suite de `claude plugin eval` (https://code.claude.com/docs/en/plugin-evals): cada caso
    con prompt o case.yaml, al menos un grader de un tipo válido, campos conocidos y regex que
    compilan. No corre nada: correrla gasta uso del plan."""
    evals = plugin_dir / "evals"
    if not evals.is_dir():
        return
    cases = sorted({p.parent for p in evals.rglob("prompt.md")} | {p.parent for p in evals.rglob("case.yaml")})
    for case in cases:
        if "results" in case.relative_to(evals).parts:
            continue
        prompt, case_yaml = case / "prompt.md", case / "case.yaml"
        if prompt.exists():
            fm = frontmatter(prompt.read_text(encoding="utf-8")) or {}
            for key in sorted(set(fm) - EVAL_PROMPT_FIELDS):
                err(f"{rel(prompt)}: campo '{key}' que claude plugin eval no acepta")
        if case_yaml.exists():
            text = case_yaml.read_text(encoding="utf-8")
            for key in ("schema_version", "name"):
                if not re.search(rf"^{key}:", text, re.M):
                    err(f"{rel(case_yaml)}: falta {key}")
            script = re.search(r"scaffold_script:\s*(\S+)", text)
            if script and not (case / script.group(1)).exists():
                err(f"{rel(case_yaml)}: scaffold_script {script.group(1)} no existe")
        graders = sorted((case / "graders").glob("*.md"))
        if not graders:
            err(f"{rel(case)}: caso sin graders")
        for g in graders:
            gfm = frontmatter(g.read_text(encoding="utf-8")) or {}
            kind = gfm.get("type", "")
            if kind not in EVAL_GRADERS:
                err(f"{rel(g)}: type '{kind}' no es un grader válido ({', '.join(EVAL_GRADERS)})")
                continue
            need = EVAL_GRADERS[kind]
            if need and not gfm.get(need):
                err(f"{rel(g)}: un grader {kind} necesita '{need}'")
            for key in ("pattern", "input_match"):
                if gfm.get(key):
                    try:
                        re.compile(gfm[key].strip("'\""))
                    except re.error as e:
                        err(f"{rel(g)}: {key} no compila ({e})")


def personal_words():
    words = set()
    market = load_json(ROOT / ".claude-plugin" / "marketplace.json") or {}
    sources = [market.get("owner", {}).get("name", "")]
    for manifest in ROOT.glob("plugins/*/.claude-plugin/plugin.json"):
        author = (load_json(manifest) or {}).get("author", {})
        sources.append(author.get("name", "") if isinstance(author, dict) else str(author))
    for s in sources:
        for w in re.findall(r"[A-ZÁÉÍÓÚÑ][a-záéíóúñ]{3,}", s):
            words.add(w)
    return words - {"Anthropic", "Emil", "Kowalski", "Claude"}


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    for path in ROOT.rglob("*.json"):
        if ".git" not in path.parts and "node_modules" not in path.parts:
            load_json(path)

    market = load_json(ROOT / ".claude-plugin" / "marketplace.json")
    if market is None:
        return report()
    for field in ("name", "owner", "plugins"):
        if field not in market:
            err(f"marketplace.json: falta '{field}'")
    seen = set()
    skills_by_plugin = {}
    for p in market.get("plugins", []):
        name = p.get("name", "?")
        if name in seen:
            err(f"marketplace.json: plugin duplicado '{name}'")
        seen.add(name)
        if not p.get("description"):
            err(f"marketplace.json: '{name}' sin description")
        src = p.get("source")
        if isinstance(src, str):
            pdir = (ROOT / src).resolve()
            manifest_path = pdir / ".claude-plugin" / "plugin.json"
            if not manifest_path.exists():
                err(f"marketplace.json: '{name}' apunta a {src} sin .claude-plugin/plugin.json")
                continue
            manifest = load_json(manifest_path) or {}
            if manifest.get("name") != name:
                err(f"{rel(manifest_path)}: name '{manifest.get('name')}' ≠ '{name}' del marketplace")
            if "version" in manifest and not SEMVER.match(manifest["version"]):
                err(f"{rel(manifest_path)}: version '{manifest['version']}' no es semver")
            for key in sorted(set(manifest) - MANIFEST_FIELDS):
                hint = (" (el icono se toma de .claude-plugin/icon.png sin declararlo)"
                        if key == "icon" else "")
                err(f"{rel(manifest_path)}: campo '{key}' desconocido; claude.ai lo descarta "
                    f"con un aviso{hint}")
            for lic in ("LICENSE",):
                if not (pdir / lic).exists():
                    err(f"{rel(pdir)}: falta {lic}")
            skills_by_plugin[name] = check_skills(pdir) | check_agents(pdir)
            check_hooks(pdir, manifest)
        elif isinstance(src, dict):
            kind = src.get("source")
            if kind not in ("github", "git-subdir", "url"):
                err(f"marketplace.json: '{name}' con source desconocido '{kind}'")
            if not SHA.match(src.get("sha", "")):
                err(f"marketplace.json: '{name}' no está fijado a un sha de 40 caracteres (python scripts/update-pins.py --apply)")
            inline = sorted(COMPONENT_FIELDS & set(p))
            if inline and p.get("strict") is not False:
                err(f"marketplace.json: '{name}' declara {', '.join(inline)} en la entrada; si "
                    "upstream no trae plugin.json, la entrada es el manifiesto y claude.ai "
                    "omite el plugin sin \"strict\": false")
        else:
            err(f"marketplace.json: '{name}' sin source")

    vendored = ROOT / "scripts" / "vendored.lock"
    if vendored.exists():
        for line in vendored.read_text(encoding="utf-8").splitlines():
            if line.strip() and not line.startswith("#"):
                parts = line.split()
                if len(parts) != 2 or not SHA.match(parts[1]):
                    err(f"scripts/vendored.lock: línea inválida '{line}'")

    metodo = ROOT / "plugins" / "metodo"
    if metodo.exists():
        own = skills_by_plugin.get("metodo", set())
        texts = list(metodo.rglob("*.md")) + list(metodo.rglob("*.sh"))
        for f in texts:
            for ref in re.findall(r"metodo:([a-z][a-z0-9-]*)", f.read_text(encoding="utf-8")):
                if ref not in own:
                    err(f"{rel(f)}: referencia a metodo:{ref}, skill o agente que no existe")
        init = metodo / "skills" / "init" / "SKILL.md"
        if init.exists():
            for ref in set(re.findall(r"`(templates/[^`\s]+)`", init.read_text(encoding="utf-8"))):
                if not (metodo / ref).exists():
                    err(f"{rel(init)}: plantilla {ref} no existe")
        check_skill_files(metodo)
        check_evals(metodo)
        words = personal_words()
        for f in list(metodo.glob("skills/**/*.md")) + list(metodo.glob("templates/**/*.md")) + list(metodo.glob("hooks/*")):
            content = f.read_text(encoding="utf-8")
            for w in words:
                if re.search(rf"\b{re.escape(w)}\b", content):
                    err(f"{rel(f)}: contiene el nombre personal '{w}'; usa {{{{USUARIO}}}} o [nombre]")

    return report()


def report():
    for w in warnings:
        print(f"AVISO  {w}")
    for e in errors:
        print(f"ERROR  {e}")
    print(f"validate.py: {len(errors)} error(es), {len(warnings)} aviso(s)")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
