"""Verifica as fronteiras arquiteturais do projeto hex_map_editor.

Garante via AST que nenhum arquivo em ``core/`` importe ``PySide6``,
``PyQt*`` ou ``editor``.
"""

from __future__ import annotations

import ast
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CORE_DIR = ROOT / "core"
FORBIDDEN_PREFIXES = ("PySide6", "PyQt", "editor")


def _is_forbidden(module_name: str) -> bool:
    return any(
        module_name == prefix or module_name.startswith(f"{prefix}.")
        for prefix in FORBIDDEN_PREFIXES
    )


def check_file(path: Path) -> list[str]:
    source = path.read_text(encoding="utf-8")
    tree = ast.parse(source, filename=str(path))
    violations: list[str] = []

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if _is_forbidden(alias.name):
                    violations.append(f"{path}:{node.lineno}: import proibido '{alias.name}'")
        elif isinstance(node, ast.ImportFrom) and node.module:
            if _is_forbidden(node.module):
                violations.append(
                    f"{path}:{node.lineno}: import proibido 'from {node.module} import ...'"
                )
    return violations


def main() -> int:
    if not CORE_DIR.exists():
        print(f"ERRO: diretório {CORE_DIR} não encontrado.", file=sys.stderr)
        return 1

    violations: list[str] = []
    for py_file in sorted(CORE_DIR.rglob("*.py")):
        violations.extend(check_file(py_file))

    if violations:
        print("Violações de arquitetura detectadas:", file=sys.stderr)
        for v in violations:
            print(f"  - {v}", file=sys.stderr)
        return 1

    print("check_architecture: OK (core/ livre de PySide6, PyQt* e editor).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
