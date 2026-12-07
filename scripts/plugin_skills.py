"""Descubrimiento de skills instaladas desde un plugin del marketplace."""
import json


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
