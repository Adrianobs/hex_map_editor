# Plano de Testes — `010` Controle de Escala/Offset por Elemento (estilo Inkarnate)

## 1. Testes Unitários (`tests/unit/test_element_transform.py`)
Sem GUI, sem mocks do alvo:

1. **Aplicação de transformação válida**:
   - Aplicar `scale=1.5`, `offset_x=12.5`, `offset_y=-8.0` em um tile colocado em `objects`.
   - Verificar que `scale`, `offset_x`, `offset_y` foram atualizados e os demais atributos (`tileset_id`, `tile_id`, `anchor="bottom_center"`, `asset_file`, etc.) permanecem intactos.
2. **Validação de limites do schema**:
   - Testar que `scale` fora de `[0.25, 4.0]` (ex.: `0.1`, `5.0`) é rejeitado com `ValueError`.
   - Testar valores de borda válidos (`0.25` e `4.0`).
3. **Reset de transformação**:
   - A partir de um tile com `scale=2.0`, `offset_x=15.0`, `offset_y=-10.0`, chamar reset e validar retorno para `(1.0, 0.0, 0.0)`.
   - Verificar que reset em um tile já no padrão é *no-op* (não empilha no `UndoRedoStack`).
4. **Undo/Redo transacional**:
   - Aplicar transformação com `UndoRedoStack`, verificar `history.can_undo`.
   - Chamar `undo()` e confirmar restauração exata do estado anterior.
   - Chamar `redo()` e confirmar reaplicação exata.
5. **Segurança e casos de borda**:
   - Camada com `layer.locked = True`: tentativa de transformação levanta `PermissionError` (ou não altera tile nem histórico).
   - Coordenada sem tile: *no-op*, sem exceção e sem entrada no `UndoRedoStack`.
   - Mesma transformação atual: *no-op*, sem entrada no `UndoRedoStack`.
6. **Persistência e Schema**:
   - Serializar `HexMap` modificado e validar contra `schemas/map.schema.json`.

## 2. Testes de UI Real (`tests/ui/test_element_transform_ui.py`)
Usando `pytest-qt` abrindo `EditorMainWindow()` real (proibido mockar o alvo ou chamar métodos `_privados`):

1. **Estado inicial limpo**:
   - Abrir `EditorMainWindow()`.
   - Verificar que o inspetor de transformação está oculto quando nenhum elemento está selecionado.
2. **Seleção via ferramenta `V` e exibição do inspetor**:
   - Colocar um tile em uma célula da camada ativa (`objects`).
   - Ativar a ferramenta **Selecionar / Transformar** (atalho `V` ou botão da toolbar).
   - Clicar no hexágono com o tile; verificar que o inspetor se torna visível e reflete os valores atuais (`scale=1.0`, `offset_x=0.0`, `offset_y=0.0`).
   - Clicar em uma célula vazia; verificar que a seleção é limpa e o inspetor volta a ficar oculto.
3. **Ajuste de `scale`, `offset_x`, `offset_y` com Undo/Redo**:
   - Selecionar o tile.
   - Alterar `scale`, `offset_x` e `offset_y` pelos widgets públicos do inspetor e confirmar.
   - Verificar que o `PlacedTile` na camada foi atualizado em tempo real.
   - Acionar `Ctrl+Z` e verificar reversão para os valores anteriores; acionar `Ctrl+Y` e verificar reaplicação.
4. **Resetar transformação**:
   - Com o tile transformado, clicar no botão **Resetar transformação**.
   - Verificar retorno a `(1.0, 0.0, 0.0)` e suporte a `Ctrl+Z`.
5. **Camada bloqueada (`layer.locked`)**:
   - Travar a camada (`locked = True`).
   - Verificar que os controles do inspetor ficam desabilitados e o tile não pode ser modificado.

## 3. Verificação Final em Lote
Executar na raiz do repositório usando o ambiente virtual:
```powershell
.venv\Scripts\python.exe scripts/verify_all.py
```
O plano só é considerado cumprido com código de saída `0`.
