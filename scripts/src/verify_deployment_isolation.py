"""Verify that every Python file in deployment/ is self-contained.

Walk every .py file under deployment/ and flag any import that escapes the
service boundary:
  - `from lib.` or `import lib.`          — absolute escape to shared lib
  - `from agents.` or `import agents.`    — absolute escape to agents tree
  - relative imports whose level exceeds the file's depth from the service root
    (i.e., the import would navigate above the service root directory)

Relative imports deep inside `src/core/execution/patterns/` etc. that stay
within the service directory are intentional (Bitbucket framework) and are
NOT flagged.

Exits 0 if clean, exits 1 and prints all violations otherwise.

Usage:
    python3 scripts/src/verify_deployment_isolation.py
    python3 scripts/src/verify_deployment_isolation.py --verbose
"""
from __future__ import annotations

import ast
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEPLOY = ROOT / "deployment"


def _service_root(py_file: Path) -> Path:
    """Return the deployment service root for a given .py file.

    Service roots:
      deployment/sub-agents/<product>/<agent>/
      deployment/super-agents/<product>/
      deployment/backend/
      deployment/frontend/
    """
    parts = py_file.relative_to(DEPLOY).parts
    if parts[0] == "sub-agents" and len(parts) >= 4:
        return DEPLOY / parts[0] / parts[1] / parts[2]
    if parts[0] == "super-agents" and len(parts) >= 3:
        return DEPLOY / parts[0] / parts[1]
    if parts[0] in ("backend", "frontend"):
        return DEPLOY / parts[0]
    return DEPLOY


def _depth_from_root(py_file: Path, svc_root: Path) -> int:
    """Number of directory levels the file is below the service root.

    Example: svc_root = .../site_crawler_agent/
             py_file  = .../site_crawler_agent/src/core/a.py
             → depth = 2  (src/, core/)
    A relative import of level N from this file climbs N directories,
    so level N escapes the service if N > depth.
    """
    rel = py_file.relative_to(svc_root)
    return len(rel.parts) - 1  # subtract 1 for the filename itself


def _check_file(py_file: Path, svc_root: Path) -> list[str]:
    """Return a list of violation strings for this file, or []."""
    violations: list[str] = []
    depth = _depth_from_root(py_file, svc_root)

    try:
        tree = ast.parse(py_file.read_text(encoding="utf-8", errors="replace"))
    except SyntaxError:
        return _check_regex_fallback(py_file)

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                mod = alias.name or ""
                if mod.startswith("lib.") or mod == "lib" or \
                   mod.startswith("agents.") or mod == "agents":
                    violations.append(
                        f"line {node.lineno}: import {mod}  ← absolute escape"
                    )

        elif isinstance(node, ast.ImportFrom):
            mod = node.module or ""
            level = node.level

            # Absolute escape via absolute import name
            if mod.startswith("lib.") or mod == "lib" or \
               mod.startswith("agents.") or mod == "agents":
                violations.append(
                    f"line {node.lineno}: from {mod} import ...  ← absolute escape"
                )

            # Relative import that climbs above the service root
            if level > 0 and level > depth:
                violations.append(
                    f"line {node.lineno}: relative import level={level} but "
                    f"file is only {depth} dir(s) below service root — "
                    f"escapes boundary  (from {'.' * level}{mod or ''})"
                )

    return violations


def _check_regex_fallback(py_file: Path) -> list[str]:
    """Regex fallback for files that fail to parse as valid AST."""
    import re

    ESCAPE_RE = [
        re.compile(r"\bfrom\s+lib\b"),
        re.compile(r"\bimport\s+lib\b"),
        re.compile(r"\bfrom\s+agents\b"),
        re.compile(r"\bimport\s+agents\b"),
    ]
    violations: list[str] = []
    try:
        lines = py_file.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return violations
    for i, line in enumerate(lines, 1):
        for pat in ESCAPE_RE:
            if pat.search(line):
                violations.append(f"line {i}: {line.strip()}")
                break
    return violations


def main(argv: list[str] | None = None) -> int:
    verbose = "--verbose" in (argv or sys.argv)

    if not DEPLOY.exists():
        print(f"[ERROR] deployment/ not found at {DEPLOY}", file=sys.stderr)
        print("Run: python3 scripts/src/generate_deployment.py", file=sys.stderr)
        return 1

    total_files = 0
    violations_by_file: dict[Path, list[str]] = {}

    for py_file in sorted(DEPLOY.rglob("*.py")):
        total_files += 1
        svc_root = _service_root(py_file)
        if verbose:
            depth = _depth_from_root(py_file, svc_root)
            print(f"  depth={depth}  {py_file.relative_to(ROOT)}")
        viols = _check_file(py_file, svc_root)
        if viols:
            violations_by_file[py_file] = viols

    if violations_by_file:
        print(
            f"\n[FAIL] {len(violations_by_file)} file(s) with boundary violations "
            f"(out of {total_files} .py files scanned):\n",
            file=sys.stderr,
        )
        for f, viols in violations_by_file.items():
            print(f"  {f.relative_to(ROOT)}", file=sys.stderr)
            for v in viols:
                print(f"    {v}", file=sys.stderr)
        print(
            "\nFix: no deployment .py file may import from lib.*, agents.*, "
            "or use relative paths that climb outside its service root directory.",
            file=sys.stderr,
        )
        return 1

    print(
        f"[OK] {total_files} .py files scanned — "
        "no boundary violations found."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
