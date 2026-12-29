# Proposta — `011` Barra Lateral Esquerda: Paleta em Abas Responsiva (`Autotiles` / `Tiles`)

## Contexto e Objetivo
Atualmente, a barra lateral esquerda de `EditorMainWindow` (`editor/app.py`) exibe apenas um rótulo placeholder `"Paleta Unificada (em breve)"`.
O domínio já possui `core/asset_catalog.py` com varredura alfabética de `assets/autotiles/` e `assets/tiles/`, leitura de PNG RGBA e fatiamento de spritesheets de altura vertical ilimitada.

O objetivo desta mudança é implementar o componente **`editor/palette_panel.py`** (`AssetPalettePanel`) e integrá-lo à barra lateral esquerda do editor, permitindo selecionar visualmente qualquer autotile ou tile do catálogo global com layout responsivo (*flow layout*) e rolagem exclusivamente vertical.

## Escopo
### Incluído
- Novo módulo **`editor/palette_panel.py`** contendo o widget `AssetPalettePanel(QWidget)`:
  - Cabeçalho compacto com título `"Paleta"` e botão de recarregar catálogo (`reload_button`, preparando integração com a mudança `014`).
  - `QTabWidget` com exatamente **duas abas distintas**:
    1. **`Autotiles`**: lista todos os recortes de `catalog.autotiles` em **ordem alfabética** de `asset_file` (e `tile_index`).
    2. **`Tiles`**: lista todos os recortes de `catalog.tiles` (incluindo recortes de spritesheets de altura infinita fatiados por `core/asset_catalog.py`) em **ordem alfabética** de `asset_file` (e `tile_index`).
  - **Grade responsiva (`QListWidget` em `IconMode`)** em cada aba:
    - `viewMode = IconMode`, `resizeMode = Adjust`, `wrapping = True`, `movement = Static`, `flow = LeftToRight`.
    - `uniformItemSizes = True`, ícones nítidos em PNG RGBA (preservando canal alfa real via `QImage(..., Format_RGBA8888)` / `QPixmap`).
    - Adaptação automática do número de colunas conforme a largura da barra lateral: ao alargar, mais itens lado a lado; ao estreitar, menos itens por linha.
  - **Rolagem exclusivamente vertical:**
    - `Qt.ScrollBarPolicy.ScrollBarAlwaysOff` na barra horizontal em ambas as abas.
    - Barra vertical (`ScrollBarAsNeeded`) fluida para grandes catálogos e spritesheets verticais longos.
  - **Metadados e feedback visual:**
    - Miniatura PNG RGBA real para cada item (extraída via `core.asset_catalog.extract_tile_rgba`).
    - Tooltip informativo com `asset_file` e `tile_index` (ex.: `grama.png (#0)`).
    - Destaque visual claro do item selecionado (com seleção exclusiva entre as duas abas: selecionar na aba `Tiles` limpa a seleção visual na aba `Autotiles` e vice-versa).
  - **Sinais e API pública:**
    - `asset_selected = Signal(object)` emitindo o `TileSlice` selecionado.
    - `reload_requested = Signal()` emitido ao clicar no botão de recarregar.
    - `set_catalog(catalog: AssetCatalog) -> None` para popular/atualizar ambas as abas.
    - `select_asset(asset_kind: AssetKind, asset_file: str, tile_index: int) -> bool` para sincronização externa (ex.: Conta-gotas), trocando automaticamente para a aba correspondente se encontrado.
    - `clear_selection() -> None`.
    - Propriedade/método `selected_slice() -> TileSlice | None`.
- **Integração em `editor/app.py` (`EditorMainWindow`):**
  - Substituir o placeholder `QLabel("Paleta Unificada (em breve)")` por `self.palette_panel = AssetPalettePanel(...)` dentro da `sidebar_dock`.
  - Carregar o catálogo global inicial com `scan_asset_catalog(Path.cwd())` (resiliente se `assets/` estiver vazio ou ausente).
  - Conectar `palette_panel.asset_selected` para atualizar `self._active_tile_template` via `set_active_tile_template(...)` (preservando `asset_kind`, `asset_file`, `tile_index`, `tileset_id`, `tile_id` e `anchor`).
  - Conectar `palette_panel.reload_requested` para reexecutar `scan_asset_catalog(...)` e atualizar o painel.
  - Ao capturar um tile/autotile via **Conta-gotas** (`pick_tile_at`), sincronizar a seleção visual na paleta via `palette_panel.select_asset(...)` e a aba correspondente.

### Fora de Escopo
- Não alterar `core/asset_catalog.py` ou qualquer módulo de `core/` (domínio já atende ao contrato necessário).
- Não implementar gerenciamento de Camadas, Árvore de Mapas ou Minimapa (escopo da mudança `012`).
- Não implementar o gerador procedural de assets (escopo da mudança `014`).
- Sem `runtime/`, `pygame-ce`, colisão ou eventos de jogo.

## Fronteiras Arquiteturais
- `core/` permanece 100% puro (sem imports de `PySide6`, `PyQt*` ou `editor`).
- `editor/palette_panel.py` consome apenas tipos e funções públicas de `core/asset_catalog.py` (`AssetCatalog`, `AssetEntry`, `TileSlice`, `extract_tile_rgba`).
- `scripts/check_architecture.py` deve continuar passando sem violações.

## Riscos e Mitigações
- **Risco:** spritesheets de altura muito grande deixarem o carregamento inicial lento.
  - **Mitigação:** `scan_asset_catalog` já fatia sob demanda com `skip_transparent=True` e `include_rgba=False`; extrair miniaturas via `extract_tile_rgba` de forma limpa por entrada (carregando a imagem uma única vez por arquivo se necessário ou reutilizando o helper existente).
- **Risco:** barra de rolagem horizontal aparecer em larguras estreitas da dock.
  - **Mitigação:** configurar explicitamente `setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)` e `gridSize`/tamanho mínimo compatível com a largura mínima da dock.
