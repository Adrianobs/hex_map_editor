# Proposta — `006` — Autotiles Hexagonais de 6 Vizinhos (`core/autotile.py`)

## 1. Contexto e Objetivo
Na arquitetura do `hex_map_editor`, terrenos contínuos (como chão, florestas e regiões montanhosas) usam **autotiles hexagonais de 6 vizinhos**, codificados por um bitmask inteiro de 6 bits (`0..63`) armazenado no campo `autotile_mask` de `PlacedTile` / `TileInstance` (`core/map_model.py` e `schemas/map.schema.json`).

Esta mudança cria o módulo puro de domínio **`core/autotile.py`**, responsável por:
- Calcular o bitmask de 6 vizinhos diretos de forma determinística, reaproveitando `HEX_DIRECTIONS` e `hex_neighbors` de `core/hex_math.py`.
- Atualizar localmente o `autotile_mask` de uma única célula `(q, r)` e de seus 6 vizinhos diretos (para pincel `B` e borracha `E`).
- Recalcular em lote o `autotile_mask` de um conjunto de coordenadas afetadas mais seus 6 vizinhos diretos, sem varrer o mapa inteiro (preparando o terreno para o *flood fill* em lote da mudança `009`).

## 2. Escopo

### Dentro do escopo
- Novo arquivo `core/autotile.py` (Python puro, **proibido** importar `PySide6`, `PyQt*` ou `editor`).
- Reaproveitamento direto de `hex_neighbors` (e/ou `HEX_DIRECTIONS`) de `core/hex_math.py`:
  - Bit `0`: Leste `(1, 0)` → valor `1`
  - Bit `1`: Nordeste `(1, -1)` → valor `2`
  - Bit `2`: Noroeste `(0, -1)` → valor `4`
  - Bit `3`: Oeste `(-1, 0)` → valor `8`
  - Bit `4`: Sudoeste `(-1, 1)` → valor `16`
  - Bit `5`: Sudeste `(0, 1)` → valor `32`
- Regra de conexão explícita e determinística via helper `is_autotile(tile)` / `tiles_connect(a, b)`:
  - Um tile é autotile quando `tile is not None`, `tile.asset_kind == "autotile"` e `tile.asset_file` é uma string não vazia.
  - Dois tiles se conectam quando ambos são autotiles e possuem exatamente o mesmo `asset_file`.
- API mínima e coesa em `core/autotile.py`:
  - `compute_autotile_mask(layer: MapLayer, q: int, r: int) -> int | None`: retorna `0..63` se a célula `(q, r)` for um autotile; retorna `None` se estiver vazia ou contiver tile fixo (`asset_kind != "autotile"` ou sem `asset_file`).
  - `update_cell_and_neighbors(layer: MapLayer, q: int, r: int) -> dict[AxialCoord, int]`: recalcula o `autotile_mask` da célula `(q, r)` e apenas de seus 6 vizinhos diretos que sejam autotiles. Respeita `layer.locked` (lança `PermissionError`, consistente com `HexMap.set_tile` / `remove_tile`). Retorna apenas as coordenadas cujo `autotile_mask` foi efetivamente alterado (ou um mapa das coordenadas atualizadas com o novo valor).
  - `update_region_and_borders(layer: MapLayer, coords: Iterable[AxialCoord]) -> dict[AxialCoord, int]`: deduplica a união de `coords` com os 6 vizinhos diretos de cada coordenada e recalcula o `autotile_mask` uma única vez por célula afetada (sem varrer o restante do mapa). Respeita `layer.locked` (`PermissionError`).
  - Funções de conveniência opcionais sobre `HexMap`? Mantidas mínimas ou delegando para `layer = hex_map.get_layer(layer_id)` apenas se necessário; preferimos manter a API enxuta operando diretamente sobre `MapLayer` (desacoplada e fácil de testar).
- Testes unitários em `tests/unit/test_autotile.py`.

### Fora do escopo
- Alterações em `core/hex_math.py`, `core/map_model.py`, `schemas/map.schema.json` ou qualquer arquivo em `editor/`.
- Renderização visual de autotiles no canvas (mudança `007`).
- Ferramentas de UI (`B`, `E`, conta-gotas, balde `F`) e `UndoRedoStack` (mudanças `008` e `009`).
- Geração de PNGs de autotiles (mudança `014`).

## 3. Fronteiras Arquiteturais e Segurança
- `core/autotile.py` importa apenas stdlib + `core.hex_math` + `core.map_model`.
- Compatibilidade total com `scripts/check_architecture.py`.
- Comportamento seguro:
  - Célula vazia: ignorada com segurança (não cria tile novo, retorna `None` em `compute_autotile_mask`).
  - Tile fixo (`asset_kind == "tile"` ou `asset_kind is None`): nunca tem `autotile_mask` alterado e nunca conecta com autotiles.
  - Camada travada (`layer.locked is True`): `update_cell_and_neighbors` e `update_region_and_borders` levantam `PermissionError` sem mutar nenhum tile; `compute_autotile_mask` continua funcionando por ser somente leitura.
  - Invariante garantida: todo `autotile_mask` gravado está sempre no intervalo inteiro `0..63`.
