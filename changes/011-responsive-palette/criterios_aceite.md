# Critérios de Aceite — `011` Paleta em Abas Responsiva (`Autotiles` / `Tiles`)

1. **Duas abas distintas em `QTabWidget`:**
   - `EditorMainWindow().palette_panel` (ou componente equivalente na barra lateral esquerda) expõe um `QTabWidget` com exatamente **2 abas**: `Autotiles` e `Tiles`.
2. **Ordenação alfabética e completude:**
   - A aba `Autotiles` exibe todos os recortes não transparentes de `assets/autotiles/` em ordem alfabética de `asset_file` (e ordem crescente de `tile_index`).
   - A aba `Tiles` exibe todos os recortes não transparentes de `assets/tiles/` (incluindo spritesheets verticais fatiados por `core/asset_catalog.py`) em ordem alfabética de `asset_file` (e ordem crescente de `tile_index`).
3. **Grade responsiva (*flow layout*):**
   - Ao alargar a barra lateral esquerda, mais itens aparecem lado a lado na mesma linha.
   - Ao estreitar a barra lateral esquerda, menos itens aparecem por linha, sem cortar ou sobrepor ícones.
4. **Rolagem exclusivamente vertical:**
   - A política da barra horizontal (`horizontalScrollBarPolicy()`) é `Qt.ScrollBarPolicy.ScrollBarAlwaysOff` em ambas as abas.
   - A lista suporta rolagem vertical fluida para catálogos extensos / spritesheets altos.
5. **Miniaturas RGBA reais e tooltips:**
   - Cada item exibe ícone PNG RGBA real (preservando transparência).
   - Cada item possui tooltip contendo o nome do arquivo (`asset_file`) e o `tile_index`.
6. **Seleção exclusiva e emissão de sinal:**
   - Clicar em um item destaca-o visualmente, limpa a seleção visual da outra aba e emite `asset_selected(TileSlice)`.
   - Na `EditorMainWindow`, o clique atualiza `active_tile_template` (pincel/balde) com os metadados do asset selecionado (`asset_kind`, `asset_file`, `tile_index`).
7. **Sincronização com o Conta-gotas:**
   - Quando `pick_tile_at` captura um tile ou autotile do mapa, a paleta seleciona automaticamente o item correspondente e ativa a aba correta (`Autotiles` ou `Tiles`), se o asset existir no catálogo.
8. **Recarregamento de catálogo:**
   - Existe um botão/ação de recarregar catálogo na paleta que dispara a revarredura de `assets/` e atualiza as duas abas.
9. **Fronteiras e verificação:**
   - `core/` não importa `PySide6`, `PyQt*` ou `editor`.
   - `python scripts/verify_all.py` passa com código de saída `0`.
