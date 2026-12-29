# 001 — Bootstrap do Repositório

- **Status:** Concluído
- **Referência:** [BACKLOG.md](../../docs/BACKLOG.md)

## Resumo do que foi entregue
- Estrutura inicial do repositório (`core/`, `editor/`, `tests/`, `scripts/`, `schemas/`, `specs/`, `agents/`, `assets/`, `maps/` e `docs/`).
- Configuração de ambiente e qualidade (`pyproject.toml`, `requirements.txt`, `AGENTS.md` e `README.md`).
- Implementação mínima do núcleo (`core/`) e da janela principal (`editor/`).
- Pipeline automatizado de verificação (`scripts/verify_all.py`, `scripts/check_architecture.py`), lint (`ruff`) e testes (`tests/unit/` e `tests/ui/` com `pytest-qt`).

## Verificação
- Comando executado: `.venv\Scripts\python.exe scripts/verify_all.py`
- Resultado: passou com código de saída `0`:
  - `check_architecture`: OK (`core/` livre de `PySide6`, `PyQt*` e `editor`).
  - `ruff check .`: `All checks passed!`
  - `pytest`: `3 passed in 0.61s` (`tests\ui\test_smoke_window.py` e `tests\unit\test_placeholder_core.py`).
