# Plano de Testes — `011` Paleta em Abas Responsiva (`Autotiles` / `Tiles`)

> Sem mocks do alvo do teste e sem chamar métodos `_privados` para pular interação real da UI.

## 1. Testes Unitários (`tests/unit/`)
- Caso exista lógica auxiliar pura (ex.: conversão de `TileSlice` para `PlacedTile`), testar em `tests/unit/` sem depender de Qt.
- Confirmar que os testes existentes de `core/asset_catalog.py` continuam verdes (varredura alfabética, transparência RGBA, spritesheet vertical infinito).

## 2. Testes de Interface (`tests/ui/test_palette_panel.py`)
Usando `pytest-qt` com `EditorMainWindow()` real e um diretório temporário (`tmp_path`) contendo PNGs RGBA reais (autotiles e spritesheet vertical de tiles):

1. **Estrutura das abas e catálogo:**
   - Verifica que `window.palette_panel.tab_widget.count() == 2` com rótulos `"Autotiles"` e `"Tiles"`.
   - Popula a paleta com PNGs fora de ordem de criação (ex.: `z_terra.png`, `a_agua.png` em `autotiles/`; `m_prop.png`, `b_sheet.png` vertical em `tiles/`).
   - Confirma ordenação alfabética dos itens em cada aba e presença de todos os recortes não transparentes do spritesheet vertical.
2. **Tooltips e miniaturas reais:**
   - Verifica que cada item tem `icon().isNull() is False` e tooltip contendo `asset_file` e `tile_index`.
3. **Rolagem exclusivamente vertical:**
   - Verifica que `horizontalScrollBarPolicy() == Qt.ScrollBarPolicy.ScrollBarAlwaysOff` nas listas de ambas as abas.
4. **Responsividade (flow layout):**
   - Redimensiona a `AssetPalettePanel` / dock para uma largura estreita (ex.: `160px`) e mede o número de colunas (itens na primeira linha).
   - Redimensiona para uma largura maior (ex.: `420px`) e verifica que o número de itens lado a lado na primeira linha **aumenta** (`colunas_largo > colunas_estreito`).
5. **Seleção, exclusividade entre abas e integração com `EditorMainWindow`:**
   - Clica em um item da aba `Autotiles` (ou usa `qtbot.mouseClick` no centro do `visualItemRect`) e confirma emissão de `asset_selected`, atualização de `window.active_tile_template` com `asset_kind == "autotile"`.
   - Troca para a aba `Tiles` e clica em um item de spritesheet; confirma que `active_tile_template` passa a ter `asset_kind == "tile"` e `tile_index` correto, e que a seleção visual da aba `Autotiles` foi limpa.
6. **Sincronização com o Conta-gotas:**
   - Coloca um tile na camada ativa do mapa e aciona `window.pick_tile_at(q, r)` (ou clique com a ferramenta Conta-gotas).
   - Confirma que a aba correspondente é ativada e o item correto fica selecionado na paleta.
7. **Botão de recarregar catálogo:**
   - Adiciona um novo PNG RGBA em `tmp_path/assets/tiles/`, clica no botão de recarregar (`qtbot.mouseClick`) e confirma que o novo item aparece na aba `Tiles`.

## 3. Verificação Completa
- Executar `.venv\Scripts\python.exe scripts/verify_all.py` e confirmar código de saída `0`.
