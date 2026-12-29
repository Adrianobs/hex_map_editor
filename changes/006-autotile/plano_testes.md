# Plano de Testes — `006` — Autotiles Hexagonais de 6 Vizinhos

## 1. Testes Unitários (`tests/unit/test_autotile.py`)
Todos os testes rodam sem GUI, sem mocks do alvo e com `.venv\Scripts\python.exe -m pytest`.

| Grupo | Casos de Teste | Validação Esperada |
| :--- | :--- | :--- |
| **Bitmask básico** | Célula isolada | `compute_autotile_mask` retorna `0`. |
| **Cada direção `0..5`** | Parametrizado para cada um dos 6 vetores em `HEX_DIRECTIONS` | `compute_autotile_mask` retorna exatamente `1 << idx` (`1, 2, 4, 8, 16, 32`). |
| **6 vizinhos completos** | Célula cercada por 6 autotiles do mesmo `asset_file` | `compute_autotile_mask` retorna `63`. |
| **Regra de conexão** | Vizinho com `asset_file` diferente; vizinho com `asset_kind="tile"`; vizinho com `asset_kind=None`; vizinho vazio | Nenhum deles ativa bit na máscara. |
| **Célula não-autotile** | Célula vazia, `asset_kind="tile"`, `asset_file=None` | `compute_autotile_mask` retorna `None`. |
| **Recálculo local (`update_cell_and_neighbors`)** | Inserção de célula adjacente; remoção de célula central | Atualiza `(q, r)` e vizinhos diretos; mantém tile a distância `>= 2` intacto. |
| **Recálculo em lote (`update_region_and_borders`)** | Bloco de 3×3 / faixa contígua; iterável com coordenadas duplicadas; iterável vazio | Máscaras da região e bordas consistentes com `compute_autotile_mask`; fora da borda intacto; vazio retorna `{}`. |
| **Camada travada (`locked`)** | `layer.locked = True` | `compute_autotile_mask` lê normalmente; `update_cell_and_neighbors` e `update_region_and_borders` levantam `PermissionError` sem mutar tiles. |
| **Compatibilidade com JSON Schema** | `HexMap` com autotiles atualizados → `to_dict()` → `validate_map_dict()` | Validação passa sem erros com todos os `autotile_mask` em `0..63`. |

## 2. Testes de UI (`tests/ui/`)
- Não há novos componentes visuais nem alterações em `editor/` nesta mudança.
- Os testes de UI existentes (incluindo o smoke test `EditorMainWindow()` com `pytest-qt`) devem continuar passando via `scripts/verify_all.py`.

## 3. Comandos de Verificação (Implementador)
```powershell
.venv\Scripts\python.exe scripts/verify_all.py
```
O comando executa verificação arquitetural (`scripts/check_architecture.py`), testes unitários e testes de UI, devendo sair com código `0`.
