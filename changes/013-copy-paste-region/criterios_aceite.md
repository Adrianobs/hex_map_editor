# Critérios de Aceite — `013` Seleção, Copiar e Colar Região

## 1. Domínio Puro (`core/clipboard.py`)
- [ ] `core/clipboard.py` não importa `PySide6`, `PyQt*` nem `editor`.
- [ ] `copy_region` copia apenas células existentes na camada ativa, armazenando coordenadas relativas `(dq, dr)` a partir de uma âncora determinística.
- [ ] Todos os atributos de `PlacedTile` são preservados na cópia e na colagem: `asset_kind`, `asset_file`, `tile_index`, `scale`, `offset_x`, `offset_y` e `anchor`.
- [ ] Alterar o tile original na camada após `copy_region` **não** muta o conteúdo armazenado no clipboard (cópia defensiva).
- [ ] `paste_region` ignora silenciosamente células destino fora dos limites do mapa (`q < 0`, `r < 0`, `q >= width`, `r >= height`).
- [ ] `paste_region` respeita `layer.locked` (nenhum tile é alterado e nada é adicionado ao `UndoRedoStack` quando a camada está travada).
- [ ] Autotiles são recalculados em lote uma única vez via `update_region_and_borders` abrangendo as células coladas e suas bordas vizinhas imediatas.
- [ ] A colagem inteira gera exatamente **1 única entrada** no `UndoRedoStack` (`Ctrl+Z` desfaz tudo; `Ctrl+Y` refaz tudo, preservando `scale`, `offset_x`, `offset_y` e `autotile_mask`).

## 2. Interface e Interação (`editor/canvas.py` e `editor/app.py`)
- [ ] Existe ferramenta/modo `"select"` no `HexMapCanvas` e botão/atalho correspondente na `EditorMainWindow`.
- [ ] Arraste no modo `"select"` seleciona múltiplas células `(q, r)` dentro do retângulo e destaca visualmente a seleção no canvas.
- [ ] Pressionar `Esc` limpa a seleção atual.
- [ ] `Ctrl+C` copia os tiles da seleção na camada ativa para o clipboard interno.
- [ ] `Ctrl+V` cola os tiles na camada ativa na posição da célula alvo sob o cursor (com *ghost preview* translúcido quando aplicável), atualizando canvas e minimapa.
- [ ] `Ctrl+V` em camada travada não modifica o mapa nem o histórico.
- [ ] `Ctrl+Z` após `Ctrl+V` desfaz toda a região colada em um único passo; `Ctrl+Y` refaz a região inteira.

## 3. Verificação
- [ ] `python scripts/verify_all.py` passa com código de saída `0` (incluindo `check_architecture.py`, testes unitários, testes de UI e smoke test).
