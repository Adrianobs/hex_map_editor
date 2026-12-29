# Plano de Testes — `013` Seleção, Copiar e Colar Região

## 1. Testes Unitários (`tests/unit/test_clipboard.py`)
- **`test_copy_preserves_relative_coords_and_attributes`**:
  - Cria `HexMap` com tiles fixos e autotiles com `scale=1.6`, `offset_x=12.5`, `offset_y=-8.0`, `anchor="bottom_center"`.
  - Chama `copy_region` e valida deslocamentos relativos à âncora e igualdade de todos os campos de `PlacedTile`.
- **`test_copy_is_defensive_against_source_mutation`**:
  - Copia uma região, modifica/remove os tiles na camada original e confirma que o clipboard permanece inalterado.
- **`test_paste_clips_out_of_bounds_cells`**:
  - Copia uma região `2×2` e cola perto da borda inferior direita (`width-1, height-1`).
  - Verifica que apenas células dentro de `[0, width) × [0, height)` são criadas.
- **`test_paste_respects_locked_layer`**:
  - Trava a camada (`layer.locked = True`) e tenta colar.
  - Confirma que nenhum tile é inserido/modificado e que `UndoRedoStack` não recebe nova entrada.
- **`test_paste_recalculates_autotiles_in_single_batch`**:
  - Copia e cola um bloco de autotiles ao lado de autotiles existentes.
  - Confirma que `autotile_mask` é atualizado corretamente nas células coladas e nos vizinhos de borda usando `update_region_and_borders` em uma única chamada.
- **`test_paste_undo_redo_single_history_entry`**:
  - Executa `paste_region` com `UndoRedoStack`.
  - Confirma `undo_count` incrementado em **1**.
  - Executa `undo()` e verifica restauração completa do estado anterior (inclusive `scale`, `offset_x`, `offset_y` e `autotile_mask`).
  - Executa `redo()` e verifica reaplicação integral da região colada.

## 2. Testes de UI (`tests/ui/test_copy_paste_region_ui.py`)
Usando `pytest-qt` abrindo `EditorMainWindow()` real (sem mocks do alvo nem chamadas a métodos `_privados`):
- **`test_select_region_and_clear_with_esc`**:
  - Ativa a ferramenta `"select"`, simula clique e arraste no canvas sobre múltiplas células.
  - Verifica que `selected_region` contém as células esperadas.
  - Envia tecla `Esc` via `qtbot.keyClick` e confirma que `selected_region` é esvaziada.
- **`test_copy_paste_undo_redo_via_shortcuts`**:
  - Pinta/posiciona tiles com `scale`/`offset_x`/`offset_y` customizados na camada ativa.
  - Seleciona a região no canvas e pressiona `Ctrl+C`.
  - Move o cursor para outra célula válida no canvas e pressiona `Ctrl+V`.
  - Verifica que os tiles foram colados preservando `scale`, `offset_x`, `offset_y` e `anchor`.
  - Pressiona `Ctrl+Z` e confirma que toda a colagem foi desfeita em 1 única ação.
  - Pressiona `Ctrl+Y` e confirma que toda a colagem foi refeita.
- **`test_paste_blocked_on_locked_layer_ui`**:
  - Copia uma região, trava a camada ativa pelo painel de camadas (ou propriedade pública) e pressiona `Ctrl+V`.
  - Confirma que a camada permanece inalterada.

## 3. Verificação Geral
- Executar `.venv\Scripts\python.exe scripts/verify_all.py` ao final da implementação.
