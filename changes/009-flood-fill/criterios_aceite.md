# Critérios de Aceite — `009` Balde em Lote (*Flood Fill*) (`F`)

## A. Fronteira Arquitetural e Domínio (`core/flood_fill.py`)
- [ ] **CA-01:** `core/flood_fill.py` existe e não importa `PySide6`, `PyQt*` nem `editor`.
- [ ] **CA-02:** O preenchimento usa exclusivamente os 6 vizinhos diretos de `core.hex_math.hex_neighbors`.
- [ ] **CA-03:** A travessia da região conectada é iterativa (BFS com `deque` ou DFS com pilha explícita), sem recursão, suportando áreas grandes sem `RecursionError`.
- [ ] **CA-04:** O preenchimento respeita os limites do mapa (`0 <= q < hex_map.width` e `0 <= r < hex_map.height`). Coordenada inicial fora dos limites é *no-op*.

## B. Execução em Lote e Autotiles
- [ ] **CA-05:** Todas as células da região conectada são atualizadas na matriz da camada antes do recálculo de autotiles.
- [ ] **CA-06:** `update_region_autotiles` (de `core/autotile.py`) é chamado **exatamente 1 vez** por operação de balde (não célula a célula), atualizando apenas a região preenchida e suas bordas vizinhas imediatas.
- [ ] **CA-07:** Funciona corretamente para **autotiles** (`asset_kind == "autotile"`), deixando os `autotile_mask` (`0..63`) coerentes na região preenchida e nos vizinhos afetados.
- [ ] **CA-08:** Funciona corretamente para **tiles fixos** (`asset_kind == "tile"`), sem corromper `autotile_mask` de tiles fixos.

## C. Histórico (`UndoRedoStack`) e Segurança
- [ ] **CA-09:** Cada operação de balde efetiva gera **exatamente 1 entrada** no `UndoRedoStack` (`undo_count` incrementa em `1`).
- [ ] **CA-10:** `Ctrl+Z` (`undo()`) desfaz o balde inteiro de uma vez, restaurando tiles anteriores e `autotile_mask` corretos na região e nas bordas.
- [ ] **CA-11:** `Ctrl+Y` (`redo()`) refaz o balde inteiro de uma vez, reaplicando tiles e `autotile_mask` corretos.
- [ ] **CA-12:** Em camada com `layer.locked == True`, nenhuma célula é alterada e nenhuma entrada é adicionada ao `UndoRedoStack`.
- [ ] **CA-13:** Quando a célula inicial já possui o mesmo tile de destino (*no-op*), nenhuma célula é alterada, `update_region_autotiles` não é chamado desnecessariamente e o `UndoRedoStack` não é poluído.

## D. Interface (`editor/app.py` e `editor/canvas.py`)
- [ ] **CA-14:** Existe um botão **Balde** na toolbar superior de `EditorMainWindow` com tooltip informativo indicando o atalho `F`.
- [ ] **CA-15:** O atalho `F` ativa a ferramenta Balde na janela principal.
- [ ] **CA-16:** Clicar no canvas com a ferramenta Balde ativa preenche a região conectada na camada ativa e permite desfazer (`Ctrl+Z`) e refazer (`Ctrl+Y`) a região inteira em 1 passo.

## E. Verificação Final
- [ ] **CA-17:** `python scripts/verify_all.py` passa integralmente com código de saída `0`.
