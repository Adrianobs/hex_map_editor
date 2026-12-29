# hex_map_editor

Editor visual de mapas hexagonais levemente isométricos construído em **Python 3.12** e **PySide6**, seguindo **Spec-Driven Development (SDD)**.

## Escopo
- Foco exclusivo em edição visual de mapas (sem `runtime/`, sem `pygame-ce`, sem colisão, sem eventos e sem variáveis).
- Projeção hexagonal levemente isométrica (`iso_y_scale` padrão `0.70`, faixa sugerida `0.65`–`0.75`).
- Suporte dinâmico a **N camadas** (visibilidade, opacidade, trava e ordem de desenho).
- Autotiles hexagonais por bitmask de 6 vizinhos + tiles fixos em PNG RGBA com transparência real.
- Exportação para **JSON** e **PNG**.

## Preparação do ambiente (Windows 11)

```powershell
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
```

## Como executar

```powershell
.venv\Scripts\python -m editor
```

## Como verificar tudo

```powershell
.venv\Scripts\python scripts/verify_all.py
```

O pipeline executa em sequência:
1. `python scripts/check_architecture.py`
2. `ruff check .`
3. `pytest` (incluindo smoke test de `python -m editor`)
