# Proposta — Mudança `008`: Undo/Redo Stack e Ferramentas Básicas (`B`, `E`, Conta-gotas)

## 1. Contexto e Objetivo
Com o canvas interativo (`007`), o cálculo de autotiles hexagonais (`006`) e o modelo de mapa com 4 camadas padrão (`003`) já prontos, o editor precisa de um histórico transacional reversível e das ferramentas essenciais de edição direta no mapa: **Pincel (`B`)**, **Borracha (`E`)** e **Conta-gotas (`I` / `Alt+Clique`)**.

Esta mudança entrega:
1. Um **`UndoRedoStack` transacional** em Python puro (`core/history.py`), preparado para agrupar arrastes contínuos e operações em lote (incluindo o *flood fill* da mudança `009`).
2. Integração das ferramentas **Pincel (`B`)**, **Borracha (`E`)** e **Conta-gotas (`I` / `Alt+Clique`)** ao `HexMapCanvas` e `EditorMainWindow`.
3. Ações na toolbar e atalhos `B`, `E`, `I`, `Ctrl+Z` e `Ctrl+Y` com estado habilitado/desabilitado coerente.

## 2. Fronteira Arquitetural (`core/` vs `editor/`)
- **`core/history.py`** (novo módulo puro — proibido importar `PySide6`, `PyQt*` ou `editor`):
  - `TileChange`: dataclass imutável representando a alteração de uma única célula `(q, r)` (`before: PlacedTile | None`, `after: PlacedTile | None`), armazenando cópias defensivas para evitar mutação acidental.
  - `LayerTilesCommand`: comando reversível que aplica um lote de alterações `dict[AxialCoord, TileChange]` em uma `MapLayer` pelo `layer_id` (ou referência direta à camada).
    - `apply(map_data)` e `revert(map_data)` aplicam `after` / `before` respeitando `layer.locked` (lança `PermissionError` se bloqueada).
    - Após aplicar ou reverter o lote, chama `update_region_and_borders(layer, changed_coords)` de `core/autotile.py` para manter o `autotile_mask` consistente nas células afetadas e nos 6 vizinhos diretos.
  - `UndoRedoStack`:
    - `push(command, *, execute: bool = True)`: empilha um comando (limpando a pilha de *redo*) e opcionalmente o executa.
    - `begin_transaction(label)` / `record_tile_change(layer, q, r, before, after)` / `commit_transaction()` / `cancel_transaction()`: agrupa múltiplas alterações (ex.: arraste contínuo do pincel ou da borracha, ou *flood fill* em lote da mudança `009`) em **1 única entrada** de Undo/Redo.
      - Se nenhuma célula efetivamente mudou na transação, `commit_transaction()` não empilha entrada vazia.
    - `undo() -> bool`, `redo() -> bool`, `can_undo: bool`, `can_redo: bool`, `clear()`.
    - `max_size: int | None`: limite opcional do tamanho do histórico (ao exceder, descarta as entradas mais antigas).

- **`editor/`** (PySide6, consome `core/`):
  - **`EditorMainWindow` (`editor/app.py`)** e/ou controlador de ferramentas em **`editor/canvas.py`**:
    - Enum/estado de ferramenta ativa: `ToolType` (`"brush"`, `"eraser"`, `"eyedropper"`).
    - Estado de edição: `active_layer_id` (padrão `"ground"`), `active_tile_template` (ou especificação do tile/autotile selecionado: `tileset_id`, `tile_id`, `asset_kind`, `asset_file`, `tile_index`, `anchor`).
    - Instância de `UndoRedoStack` exposta para integração com a toolbar e testes de UI.
    - **Pincel (`B`)**:
      - Clique simples e arraste contínuo (usando os sinais `hex_pressed`, `hex_moved`, `hex_released` já existentes no `HexMapCanvas`).
      - Respeita `layer.locked` (não altera a camada nem cria entrada de undo).
      - Aplica o tile/autotile ativo em cada hexágono visitado no traço, recalculando autotiles locais imediatamente para feedback visual e fechando o traço inteiro como **1 única operação** no `UndoRedoStack` ao soltar o mouse.
    - **Borracha (`E`)**:
      - Clique simples e arraste contínuo removendo tiles da camada ativa (respeitando `layer.locked`).
      - Recalcula bordas vizinhas de autotiles via `core/autotile.py`.
      - Agrupa a passada inteira em **1 única operação** no `UndoRedoStack` ao soltar o mouse.
    - **Conta-gotas (`I` ou `Alt` + clique, + botão na toolbar)**:
      - Seleciona o tile/autotile sob o cursor na camada ativa; se a camada ativa estiver vazia nessa célula, busca na camada visível mais alta (`z_index` decrescente) que possua conteúdo.
      - Sincroniza o asset ativo (`active_tile_template`) e emite sinal para futura integração com a paleta (`011`).
    - **Toolbar e Atalhos**:
      - Ações checkáveis exclusivas (`QActionGroup`): `Pincel (B)`, `Borracha (E)`, `Conta-gotas (I)`.
      - Ações de histórico: `Desfazer (Ctrl+Z)` e `Refazer (Ctrl+Y)`, com `setEnabled(can_undo / can_redo)` atualizado automaticamente a cada operação.

## 3. Fora de Escopo (para manter a mudança pequena e coesa)
- Balde / *Flood Fill* (`F`) → mudança `009`.
- Ajuste de escala/offset por instância → mudança `010`.
- Paleta visual em abas (`Autotiles` / `Tiles`) → mudança `011`.
- Painel visual de camadas/árvore/minimapa → mudança `012`.
- Seleção e Copiar/Colar → mudança `013`.

## 4. Riscos e Mitigações
- **Risco:** arraste contínuo empilhar 1 comando por célula, exigindo dezenas de `Ctrl+Z`.
  - **Mitigação:** transação iniciada em `hex_pressed` e finalizada em `hex_released` (com cancelamento seguro se o widget perder foco ou a camada estiver travada).
- **Risco:** `autotile_mask` dessincronizado após `undo()` / `redo()` de pintura ou borracha.
  - **Mitigação:** `LayerTilesCommand` sempre invoca `update_region_and_borders` para as células alteradas após aplicar `after` ou restaurar `before`.
- **Risco:** violação de fronteira arquitetural (importar Qt em `core/history.py`).
  - **Mitigação:** `core/history.py` usa apenas stdlib + `core.hex_math`, `core.map_model` e `core.autotile`, verificado por `scripts/check_architecture.py`.
