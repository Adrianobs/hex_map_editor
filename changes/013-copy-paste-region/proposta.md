# Proposta — `013` Seleção, Copiar e Colar Região

## Contexto e Objetivo
O `hex_map_editor` já conta com pintura (`B`), borracha (`E`), conta-gotas, balde em lote (`F`), controle de escala/offset por elemento (`010`), paleta responsiva (`011`) e painéis laterais de camadas, árvore de mapas e minimapa (`012`).

Falta oferecer produtividade para replicar trechos de mapa (grupos de árvores, estruturas, regiões de terreno/autotile ou composições com `scale`, `offset_x`, `offset_y` e `anchor` customizados). O objetivo desta mudança é adicionar:
1. **Área de transferência interna pura (`core/clipboard.py`)** sem dependências de GUI.
2. **Ferramenta de seleção de região no `HexMapCanvas`** (`editor/canvas.py`) com destaque visual, limpeza com `Esc` e *ghost preview* para colagem.
3. **Ações `Ctrl+C` (Copiar) e `Ctrl+V` (Colar)** integradas em `EditorMainWindow` (`editor/app.py`), respeitando `layer.locked`, limites do mapa, recálculo de autotiles em lote e consolidação em **1 única entrada** no `UndoRedoStack`.

## Notas de Alinhamento com o Código Atual
- O modelo de tile existente em `core/map_model.py` é **`PlacedTile`** (com os atributos `asset_kind`, `asset_file`, `tile_index`, `autotile_mask`, `scale`, `offset_x`, `offset_y`, `anchor`).
- A função de recálculo em lote existente em `core/autotile.py` é **`update_region_and_borders(layer, coords)`** (já reutilizada internamente por `LayerTilesCommand` em `core/history.py`).

## Escopo
### Incluído

#### 1. Domínio puro: `core/clipboard.py`
Módulo sem qualquer import de `PySide6`, `PyQt*` ou `editor/`.
- **`ClipboardItem`** (`dataclass(frozen=True)`):
  - `dq: int`, `dr: int` — deslocamento relativo à âncora da seleção.
  - `tile: PlacedTile` — cópia defensiva (`dataclasses.replace`) preservando `asset_kind`, `asset_file`, `tile_index`, `autotile_mask`, `scale`, `offset_x`, `offset_y` e `anchor`.
- **`TileClipboard`** (ou `RegionClipboard`):
  - Armazena `items: tuple[ClipboardItem, ...]` e metadados opcionais (`source_layer_id: str | None`).
  - `is_empty -> bool`: indica se há tiles copiados.
  - `copy_region(layer: MapLayer, coords: Iterable[AxialCoord], anchor: AxialCoord | None = None) -> int`:
    - Copia apenas células presentes em `layer.tiles` dentro de `coords`.
    - Define a âncora como `anchor` se fornecida; caso contrário, usa o canto superior esquerdo `(min_q, min_r)` entre as células copiadas (com fallback seguro se a seleção não tiver tiles).
    - Salva cada tile como deslocamento relativo `(q - aq, r - ar)` com cópia defensiva.
    - Retorna a quantidade de tiles copiados.
  - `preview_targets(target_anchor: AxialCoord) -> list[tuple[AxialCoord, PlacedTile]]`:
    - Retorna os pares `((target_q + dq, target_r + dr), tile_copy)` para renderização do *ghost preview* no canvas.
  - `build_paste_command(map_data: HexMap, layer_id: str, target_anchor: AxialCoord, label: str = "Colar região") -> LayerTilesCommand`:
    - Valida existência da camada e respeita `layer.locked` (levanta `PermissionError` ou retorna comando vazio se travada — decisão consistente com `core/history.py`).
    - Ignora células destino fora dos limites do mapa (`0 <= q < map_data.width` e `0 <= r < map_data.height`).
    - Cria um único `LayerTilesCommand` com `TileChange(before=..., after=...)` apenas para células dentro do mapa, preservando `scale`, `offset_x`, `offset_y`, `anchor`, `asset_kind`, `asset_file` e `tile_index`.
  - `paste_region(map_data: HexMap, layer_id: str, target_anchor: AxialCoord, history: UndoRedoStack | None = None, label: str = "Colar região") -> dict[AxialCoord, int]`:
    - Aplica a colagem na camada ativa via `LayerTilesCommand` (ou `history.execute(command)` quando `history` for informado), garantindo:
      - **1 única entrada** no `UndoRedoStack`.
      - **1 único recálculo em lote** de autotiles via `update_region_and_borders` (escopo das células coladas e bordas vizinhas imediatas).
  - `clear() -> None`: esvazia o clipboard interno.

#### 2. Seleção de Região e *Ghost Preview* no Canvas (`editor/canvas.py`)
- Novo modo/ferramenta **`"select"`** (ex.: botão na toolbar e/ou atalho `S`).
- **Interação de seleção:**
  - Clique simples seleciona a célula `(q, r)` clicada.
  - Clique + arraste desenha um retângulo de seleção em tela (em *screen/world space*) e seleciona todas as células dentro dos limites do mapa cujo centro projetado (`hex_to_pixel`) estiver dentro do retângulo.
  - Mantém `selected_region: set[AxialCoord]` (ou `frozenset` via getter/propriedade).
  - **`Esc`** limpa a seleção atual (e cancela eventual modo de pré-visualização de colagem ativo).
- **Destaque visual:**
  - Contorno/preenchimento semitransparente nas células de `selected_region`.
  - Retângulo tracejado enquanto o usuário está arrastando.
- **Pré-visualização de colagem (*ghost preview*):**
  - Quando há conteúdo no clipboard e o usuário move o mouse sobre o canvas com o preview ativo (ou após acionar `Ctrl+V` sem cursor sobre célula válida), renderiza uma pré-visualização translúcida dos tiles deslocados para a célula sob o cursor.
  - Oculta células que cairiam fora dos limites do mapa.

#### 3. Ações e Atalhos em `EditorMainWindow` (`editor/app.py`)
- **`Ctrl+C`**: copia os tiles da `selected_region` na camada ativa para `self.clipboard` (usando `TileClipboard.copy_region`). Se a seleção estiver vazia, não altera o clipboard atual (ou informa na barra de status).
- **`Ctrl+V`**: se o clipboard não estiver vazio e a camada ativa não estiver travada (`not layer.locked`), cola na célula alvo sob o cursor (`hovered_hex` ou última célula selecionada/foco), executando `clipboard.paste_region(...)` com `self.history` para registrar **1 única operação** no `UndoRedoStack`. Atualiza canvas e minimapa em seguida.
- **`Esc`**: limpa a seleção de região e cancela o preview de colagem.
- **Segurança:** se `layer.locked` for `True`, `Ctrl+V` não altera o mapa nem empilha nada no `UndoRedoStack`, exibindo aviso discreto na barra de status.
- **Undo/Redo:** `Ctrl+Z` desfaz a colagem inteira (restaurando tiles anteriores, incluindo `scale`, `offset_x`, `offset_y` e máscaras de autotile) e `Ctrl+Y` refaz integralmente.

### Fora de Escopo
- Clipboard do sistema operacional (apenas área de transferência interna em Python puro).
- Rotação ou espelhamento de seleção.
- Copiar/colar entre múltiplas camadas simultaneamente (somente camada ativa).
- Gerador de assets multi-tema (`014`) e exportação JSON/PNG (`015`).

## Fronteiras Arquiteturais
- `core/clipboard.py` importa apenas stdlib e módulos de `core/` (`core.hex_math`, `core.map_model`, `core.history`). **NUNCA** importa `PySide6`, `PyQt*` ou `editor`.
- `editor/canvas.py` e `editor/app.py` consomem `core/clipboard.py` sem duplicar lógica de âncora, clipping ou recálculo de autotiles.
- `scripts/check_architecture.py` deve passar sem violações.

## Riscos e Mitigações
- **Risco:** colar perto da borda do mapa gerar `KeyError` ou gravar coordenadas negativas/fora de `width`/`height`.
  - **Mitigação:** filtragem centralizada em `build_paste_command` usando `0 <= q < map_data.width` e `0 <= r < map_data.height`.
- **Risco:** `autotile_mask` ficar dessincronizado após `Ctrl+V`, `Ctrl+Z` ou `Ctrl+Y`.
  - **Mitigação:** delegar aplicação/reversão ao `LayerTilesCommand` já existente em `core/history.py`, que executa `update_region_and_borders` uma única vez por operação.
