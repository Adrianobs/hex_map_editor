# Proposta — `009` Balde em Lote (*Flood Fill*) (`F`)

## 1. Objetivo
Implementar a ferramenta **Balde (*Flood Fill*)** com atalho `F`, executando o preenchimento de regiões conectadas **em lote** na camada ativa, com **um único recálculo** das máscaras de autotile (`autotile_mask`) na região e suas bordas imediatas, e consolidando toda a operação em **1 única entrada** no `UndoRedoStack`.

## 2. Escopo

### Entra nesta mudança
- **Domínio puro (`core/flood_fill.py`)**:
  - Sem importações de `PySide6`, `PyQt*` ou `editor`.
  - Função de busca/preenchimento em lote utilizando os 6 vizinhos diretos de `core.hex_math.hex_neighbors`.
  - Algoritmo **BFS/DFS iterativo** (usando `collections.deque` ou pilha explícita) dentro dos limites do mapa (`0 <= q < map.width`, `0 <= r < map.height`), evitando estouro de pilha em mapas grandes.
  - Fluxo obrigatório em 4 etapas:
    1. Identificar toda a região conectada a partir de `(start_q, start_r)` com o mesmo tile/vazio de origem.
    2. Preencher todas as células da região em `layer.tiles` de uma só vez, registrando os deltas (`before` → `after`).
    3. Executar **um único recálculo** via `update_region_autotiles(layer, filled_coords)` de `core/autotile.py`, cobrindo apenas as células preenchidas e seus vizinhos imediatos.
    4. Consolidar toda a operação como **1 única entrada** (`LayerTilesCommand`) no `UndoRedoStack` (`core/history.py`).
  - Regras de segurança e consistência:
    - Respeitar `layer.locked` (levantar `PermissionError` ou retornar sem alterar a camada nem empilhar histórico).
    - Coordenada inicial fora dos limites do mapa: *no-op*.
    - Região já preenchida com o mesmo tile de destino (*no-op*, sem poluir o `UndoRedoStack`).
    - Compatibilidade tanto com autotiles (`asset_kind == "autotile"`) quanto com tiles fixos (`asset_kind == "tile"`).
    - No caso de `asset_kind == "tile"`, não depender de `autotile_mask`; no caso de `asset_kind == "autotile"`, recalcular máscaras da região e bordas vizinhas em lote (sem recalcular célula a célula).
- **Interface (`editor/canvas.py` e `editor/app.py`)**:
  - Novo modo/ferramenta de balde no canvas (`flood_fill` / `fill` conforme convenção existente em `editor/canvas.py`).
  - Botão **Balde** na toolbar superior em `editor/app.py`, com tooltip claro e atalho `F`.
  - Ao clicar no canvas com a ferramenta Balde ativa, acionar `core/flood_fill.py` sobre a camada ativa usando o tile selecionado e o `UndoRedoStack` do editor.
- **Testes**:
  - Testes unitários em `tests/unit/test_flood_fill.py`.
  - Testes de interface real com `pytest-qt` em `tests/ui/test_flood_fill_ui.py` abrindo `EditorMainWindow()` real.

### Fora de escopo
- Controle de escala/offset por elemento (`010`).
- Paleta em abas responsiva (`011`), camadas/árvore/minimapa (`012`).
- Seleção/copiar/colar (`013`), gerador de assets (`014`), exportação PNG/JSON (`015`).
- Qualquer lógica de `runtime/`, `pygame-ce`, colisão, eventos ou variáveis de jogo.

## 3. Fronteira Arquitetural
- `core/flood_fill.py` importa apenas stdlib + módulos puros de `core/` (`core.hex_math`, `core.map_model`, `core.autotile`, `core.history`).
- `editor/canvas.py` e `editor/app.py` consomem `core/flood_fill.py` sem duplicar algoritmo de busca em largura/profundidade na UI.
- Validado automaticamente por `scripts/check_architecture.py` dentro de `scripts/verify_all.py`.

## 4. Contrato Sugerido para `core/flood_fill.py`
- Função principal (ex.: `flood_fill_layer(...)`) recebendo:
  - `hex_map: HexMap` (fornece `width`, `height` e camada),
  - `layer: MapLayer`,
  - `start_q: int, start_r: int`,
  - `replacement_tile: PlacedTile | None`,
  - `history: UndoRedoStack | None = None` (opcional, permitindo uso direto em testes ou integração transacional com a pilha do editor).
- Retorno estruturado (ex.: `FloodFillResult` dataclass ou similar) com:
  - `filled_coords: set[AxialCoord]` / `tuple[AxialCoord, ...]`,
  - `updated_masks: dict[AxialCoord, int]`,
  - `command: LayerTilesCommand | None`.
- Critério de igualdade para região conectada:
  - Duas células vazias (`None` e `None`) conectam-se entre si.
  - Para tiles preenchidos, considerar equivalentes quando tiverem o mesmo `(asset_kind, asset_file, tile_index)` (evitando que diferenças apenas de `autotile_mask` interrompam o preenchimento de um terreno contínuo).
  - Para detecção de *no-op* (mesmo tile já aplicado), verificar se `origin` já corresponde a `replacement_tile` (ignorando `autotile_mask` no caso de autotile).

## 5. Estratégia de Implementação em Lote
1. Validar limites `(0 <= start_q < width, 0 <= start_r < height)` e `layer.locked`.
2. Verificar se a célula inicial já contém o `replacement_tile` (*no-op*).
3. Executar BFS iterativo (`deque`) usando `hex_neighbors(q, r)` para coletar toda a região conectada.
4. Aplicar `replacement_tile` (clonado via `dataclasses.replace`) em todas as células da região, montando `changes: dict[AxialCoord, TileChange]`.
5. Chamar **uma única vez** `update_region_autotiles(layer, changes.keys())`.
6. Criar `LayerTilesCommand(layer_id=layer.id, changes=changes, label="Balde (Flood Fill)")` e empurrar no `history` com `execute=False` (já aplicado em lote) — garantindo 1 única entrada no `UndoRedoStack`.
