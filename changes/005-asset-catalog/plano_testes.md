# Plano de Testes — `005` Catálogo Global de Assets (`core/asset_catalog.py`)

## 1. Testes Unitários (`tests/unit/test_asset_catalog.py`)
Todos usando `tmp_path` do `pytest` e PNGs reais gerados em tempo de teste (com `Pillow`), sem mocks do alvo e sem tocar métodos `_privados`.

1. **Varredura e ordenação alfabética:**
   - Criar `assets/autotiles/` com `zeta.png`, `Alpha.png`, `beta.png` e `assets/tiles/` com `z_obj.png`, `a_obj.png`.
   - Verificar que `autotiles` e `tiles` estão separados corretamente com `asset_kind="autotile"` e `asset_kind="tile"`.
   - Verificar ordenação case-insensitive determinística.

2. **Leitura de PNG RGBA com transparência real:**
   - Criar PNG com canal alfa (pixel opaco, semi-transparente `alpha=128`, transparente `alpha=0`).
   - Verificar preservação do canal alfa ao ler os dados/recorte da célula.

3. **Fatiamento de spritesheet vertical (altura infinita):**
   - Criar spritesheet de largura fixa (ex.: `2` colunas × `32` px = `64` px) e altura grande (ex.: `12` linhas × `32` px = `384` px) com cores distintas por célula.
   - Verificar ordem esquerda → direita, cima → baixo.
   - Verificar `column`, `row`, `x`, `y` e `tile_index` sequencial (`0..N`).

4. **Filtro de células 100% transparentes:**
   - Criar spritesheet `2×2` onde apenas 3 células têm pixels opacos e 1 célula é 100% transparente.
   - Com `skip_transparent=True`: apenas 3 recortes retornados.
   - Com `skip_transparent=False`: todos os 4 recortes retornados.

5. **Compatibilidade com `core/map_model.py`:**
   - Construir um `PlacedTile` usando `asset_kind`, `asset_file` e `tile_index` vindos de um `TileSlice` do catálogo e validar via `validate_map_dict`.

6. **Tratamento limpo de casos extremos:**
   - Pastas `assets/autotiles/` e `assets/tiles/` inexistentes → catálogo vazio, sem exceção.
   - Pastas vazias → catálogo vazio, sem exceção.
   - Presença de arquivos não-PNG (`.txt`, `.md`) → ignorados.
   - PNG corrompido (bytes inválidos) → ignorado com entrada em `warnings`, sem impedir leitura dos demais PNGs válidos.
   - PNG com dimensões menores que `tile_width`/`tile_height` → ignorado com entrada em `warnings`.

## 2. Testes de UI (`tests/ui/`)
- Como a mudança `005` é puramente de domínio (`core/asset_catalog.py`) e ainda não altera a interface gráfica (a paleta em abas será feita na mudança `011`), o smoke test existente em `tests/ui/` (abrindo `EditorMainWindow()` real via `pytest-qt` e validando `python -m editor`) garante que o editor continua subindo e fechando limpo.

## 3. Verificação Final
- Executar `.venv\Scripts\python.exe scripts/verify_all.py` e garantir código de saída `0`.
