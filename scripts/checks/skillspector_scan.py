#!/usr/bin/env python3
"""Escanea las carpetas con SKILL.md con NVIDIA SkillSpector en modo estático."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys


def bundle_hash(directory):
    digest = hashlib.sha256()
    for path in sorted(directory.rglob("*")):
        if path.is_symlink() or (not path.is_file() and not path.is_dir()):
            return None
        if path.is_file():
            digest.update(path.relative_to(directory).as_posix().encode("utf-8") + b"\0")
            digest.update(hashlib.sha256(path.read_bytes()).digest())
    return digest.hexdigest()


def scan(root, baseline=None, manifests=None):
    root = Path(root).resolve(strict=True)
    if not root.is_dir():
        raise ValueError("La ruta de escaneo debe ser una carpeta")
    baseline = baseline or {}
    scanner = shutil.which("skillspector")
    if scanner is None:
        raise ValueError("Falta skillspector en el PATH")
    scanner = str(Path(scanner).resolve())
    if manifests is None:
        manifests = sorted(root.rglob("SKILL.md"))
        if not manifests:
            raise ValueError("No se encontró ningún SKILL.md")

    def inspect(manifest):
        relative = manifest.relative_to(root).as_posix()
        path = json.dumps(relative, ensure_ascii=True)
        if manifest.is_symlink() or not manifest.is_file():
            return False, f"- {path}: manifiesto no regular"
        try:
            result = subprocess.run(
                [scanner, "scan", str(manifest.parent), "--no-llm",
                 "--fail-on-incomplete", "--format", "json"],
                capture_output=True, encoding="utf-8", errors="replace", timeout=180,
                cwd=root.parent,
            )
            report = json.loads(result.stdout)
            assessment = report["risk_assessment"]
            recommendation = assessment["recommendation"]
            severity = assessment["max_issue_severity"]
            score = int(assessment["score"])
            complete = report["analysis_completeness"]["is_complete"] is True
            executed = report["execution_successful"] is True
            ok = result.returncode == 0 and complete and executed
            status = "OK" if ok else "FALLO"
            accepted = baseline.get(relative)
            if result.returncode == 1 and executed and accepted:
                if bundle_hash(manifest.parent) == accepted["sha256"]:
                    ok, status = True, "ALERTA PREEXISTENTE"
            findings = report["analysis_completeness"]["findings_after_filtering"]
            rules = sorted({issue["id"] for issue in report["issues"]})
            return ok, (
                f"- {path}: {status}, "
                f"{json.dumps(recommendation)} ({score}/100), "
                f"severidad máxima {json.dumps(severity)}, {int(findings)} hallazgo(s), "
                f"cobertura {'completa' if complete else 'incompleta'}, reglas {json.dumps(rules)}"
            )
        except subprocess.TimeoutExpired:
            return False, f"- {path}: SkillSpector superó el límite de 180 segundos"
        except (OSError, ValueError, KeyError, TypeError):
            return False, f"- {path}: SkillSpector no produjo un informe válido"

    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(inspect, manifests))
    return all(ok for ok, _ in results), [
        f"SkillSpector: {len(results)} skill(s)", *(line for _, line in results)
    ]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--baseline", type=Path, help="alertas preexistentes por huella de la skill")
    args = parser.parse_args()
    try:
        baseline = json.loads(args.baseline.read_text(encoding="utf-8")) if args.baseline else None
        ok, lines = scan(args.root, baseline=baseline)
    except (OSError, ValueError) as exc:
        print(f"SkillSpector: {exc}", file=sys.stderr)
        return 1
    print("\n".join(lines))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
