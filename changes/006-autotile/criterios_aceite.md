# Critérios de Aceite — `006` — Autotiles Hexagonais de 6 Vizinhos

1. **Módulo puro e fronteira arquitetural**
   - `core/autotile.py` existe e **não** importa `PySide6`, `PyQt*` nem `editor`.
   - `scripts/check_architecture.py` passa sem erros.

2. **Mapeamento determinístico de bits `0..5`**
   - Reaproveita `hex_neighbors` / `HEX_DIRECTIONS` de `core/hex_math.py`.
   - Cada direção `i` (`0..5`) ativa exclusivamente o bit `1 << i`:
     - `0` → Leste `(1, 0)` → `1`
     - `1` → Nordeste `(1, -1)` → `2`
     - `2` → Noroeste `(0, -1)` → `4`
     - `3` → Oeste `(-1, 0)` → `8`
     - `4` → Sudoeste `(-1, 1)` → `16`
     - `5` → Sudeste `(0, 1)` → `32`
   - Célula isolada resulta em `autotile_mask == 0`.
   - Célula cercada pelos 6 vizinhos do mesmo autotile resulta em `autotile_mask == 63`.

3. **Regra de conexão**
   - Dois vizinhos só se conectam quando ambos têm `asset_kind == "autotile"` e o mesmo `asset_file` (não vazio).
   - Autotiles com `asset_file` diferente **não** se conectam.
   - Tiles fixos (`asset_kind == "tile"`), tiles sem `asset_kind` e células vazias **não** se conectam e nunca têm `autotile_mask` alterado.

4. **Recálculo local (célula + 6 vizinhos)**
   - `update_cell_and_neighbors(layer, q, r)` atualiza apenas `(q, r)` e seus 6 vizinhos diretos que contenham autotile.
   - Não altera tiles a distância hexagonal `>= 2`.
   - Funciona corretamente após remoção/apagamento de uma célula `(q, r)` (os vizinhos perdem o bit correspondente).

5. **Recálculo em lote (região + bordas)**
   - `update_region_and_borders(layer, coords)` processa a união deduplicada de `coords` e dos 6 vizinhos diretos de cada coordenada, recalculando cada célula afetada no máximo uma vez.
   - Funciona corretamente com iterável vazio (retorna `{}` sem erros).
   - Não altera tiles fora da região + borda de distância 1.

6. **Camadas travadas (`locked`) e compatibilidade com schema**
   - `update_cell_and_neighbors` e `update_region_and_borders` levantam `PermissionError` quando `layer.locked` é `True`, sem modificar a camada.
   - `compute_autotile_mask` funciona em camada travada (somente leitura).
   - Um `HexMap` após atualização serializa via `to_dict()` e passa em `validate_map_dict()` (`schemas/map.schema.json`).

7. **Pipeline verde**
   - `python scripts/verify_all.py` passa com código de saída `0`.
