"""Executa o pipeline completo de verificação do hex_map_editor.

Etapas:
1. python scripts/check_architecture.py
2. ruff check .
3. pytest
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def run_step(name: str, cmd: list[str]) -> int:
    print(f"\n==> [{name}] {' '.join(cmd)}")
    result = subprocess.run(cmd, cwd=ROOT)
    if result.returncode != 0:
        print(f"FALHA em [{name}] (exit code {result.returncode})", file=sys.stderr)
    return result.returncode


def main() -> int:
    python = sys.executable
    steps = [
        ("architecture", [python, str(ROOT / "scripts" / "check_architecture.py")]),
        ("ruff", [python, "-m", "ruff", "check", "."]),
        ("pytest", [python, "-m", "pytest"]),
    ]

    for name, cmd in steps:
        code = run_step(name, cmd)
        if code != 0:
            return code

    print("\nverify_all: TODOS OS CHECKS PASSARAM.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
