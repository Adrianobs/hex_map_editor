# Proposta — `007`: Canvas Hexagonal Interativo, Y-Sorting, Escala 3D, Grade, Zoom e Pan

## 1. Objetivo
Implementar o widget `HexMapCanvas` em `editor/canvas.py` e integrá-lo como área central da `EditorMainWindow` em `editor/app.py`, fornecendo renderização interativa de mapas hexagonais levemente isométricos com:
- Suporte às **N camadas** do `MapData` respeitando `z_index`, `visible` e `opacity` com transparência real (`QPainter` com canal alfa preservado).
- Projeção levemente isométrica controlada por `iso_y_scale` (padrão `0.70`) em toda a conversão tela ↔ mundo ↔ `(q, r)`.
- **Escala 3D, offset e âncora** (`"center"` para chão/decoração e `"bottom_center"` para objetos/alados com `scale > 1.0`, ex.: `1.3`).
- ***Y-Sorting*** dentro das camadas de objetos/alados para profundidade visual correta.
- **Grade hexagonal** ligável/desligável (atalho `G`) usando `hex_corners()` de `core/hex_math.py`.
- **Zoom centrado no cursor** (roda do mouse com limites mínimo/máximo seguros) e **Pan fluido** (botão do meio do mouse ou `Espaço` + arraste esquerdo).
- **API limpa e sinais Qt** prontos para as ferramentas da mudança `008` (`B`, `E`, Conta-gotas).

## 2. Escopo e Fronteiras Arquiteturais
- **Alterações permitidas (na etapa do Implementador):**
  - Novo módulo: `editor/canvas.py` (`HexMapCanvas`, cache leve de `QPixmap`/`QImage` para sprites RGBA, helpers puros de câmera/transformação tela ↔ mundo).
  - Atualização mínima: `editor/app.py` (substituir `canvas_placeholder` por `HexMapCanvas` como widget central, conectando ação/atalho `G` se necessário).
  - Novos testes: `tests/unit/test_canvas_math.py` e `tests/ui/test_canvas_ui.py`.
- **Restrições estritas:**
  - `core/` **não** deve ser alterado nem receber dependências de GUI.
  - `editor/canvas.py` **consome** `core/hex_math.py`, `core/map_model.py`, `core/asset_catalog.py` e `core/autotile.py` sem duplicar lógica de domínio (fórmula axial, vizinhos, cálculo de bitmask, fatiamento de PNG).
  - Nenhuma ferramenta de pintura/edição (`B`, `E`, Conta-gotas, `UndoRedoStack`) entra nesta mudança — pertencem à `008`.

## 3. Design Técnico (`editor/canvas.py`)

### 3.1 Modelo de Câmera e Conversão Tela ↔ Mundo ↔ `(q, r)`
- Estado da câmera:
  - `zoom: float` (padrão `1.0`, limites seguros `MIN_ZOOM = 0.25`, `MAX_ZOOM = 4.0`).
  - `pan_x: float`, `pan_y: float` (deslocamento em pixels de tela a partir da origem do mundo).
- Conversões públicas:
  - `world_to_screen(wx: float, wy: float) -> QPointF`: `(wx * zoom + pan_x, wy * zoom + pan_y)`.
  - `screen_to_world(sx: float, sy: float) -> tuple[float, float]`: `((sx - pan_x) / zoom, (sy - pan_y) / zoom)`.
  - `screen_to_hex(sx: float, sy: float) -> tuple[int, int]`: delega para `core.hex_math.pixel_to_hex(wx, wy, map.hex_size, map.iso_y_scale, map.orientation)`.
  - `hex_to_screen(q: int, r: int) -> QPointF`: delega para `core.hex_math.hex_to_pixel(...)` e aplica `world_to_screen`.
- **Zoom centrado no cursor (`wheelEvent`):**
  - Antes de aplicar o novo `zoom` (clampado em `[MIN_ZOOM, MAX_ZOOM]`), registra `world_before = screen_to_world(cursor_x, cursor_y)`.
  - Após atualizar `zoom`, recalcula `pan_x = cursor_x - world_before[0] * zoom` e `pan_y = cursor_y - world_before[1] * zoom`, mantendo o ponto sob o cursor imóvel.
- **Pan fluido:**
  - Botão do meio (`Qt.MouseButton.MiddleButton`) ou `Espaço` pressionado + arraste com botão esquerdo (`Qt.MouseButton.LeftButton`).
  - Atualiza `pan_x` / `pan_y` pelo delta do mouse, emite `camera_changed(zoom, pan_x, pan_y)` e dispara `update()`.

### 3.2 Renderização de Camadas, Opacidade e *Y-Sorting*
- Camadas ordenadas por `(layer.z_index, ordem_original)`.
- Camadas com `visible == False` ou `opacity <= 0.0` são ignoradas.
- Para cada camada visível:
  - Aplica `painter.save()` / `painter.setOpacity(layer.opacity)` / `painter.restore()` para compor transparência real com canal alfa preservado.
  - Determina a ordem de desenho dos tiles da camada:
    - Camadas com `id` em `("objects", "overhead")` (ou que possuam tiles com `anchor == "bottom_center"`): ordenação por **Y-sorting** usando `(anchor_y, anchor_x, r, q)`, onde `anchor_y = base_y + tile.offset_y` (garantindo que elementos mais abaixo na tela desenhem por cima dos de trás).
    - Demais camadas (`ground`, `ground_decor`): ordem determinística por `(r, q)`.
- **Cálculo de tamanho, âncora e offset de cada `PlacedTile`:**
  - Posição base do hexágono: `cx, cy = hex_to_pixel(q, r, hex_size, iso_y_scale, orientation)`.
  - Tamanho base em pixels de mundo: derivado de `hex_size` (ex.: `base_w = 2.0 * hex_size` ou proporção do sprite RGBA preservando aspecto) multiplicado por `tile.scale` (permitindo `scale > 1.0`, ex.: `1.3`).
  - `anchor == "center"`: centralizado em `(cx + tile.offset_x, cy + tile.offset_y)`.
  - `anchor == "bottom_center"`: borda inferior centralizada em `(cx + tile.offset_x, cy + tile.offset_y)`.
- **Fallback visual quando não há PNG carregado no catálogo:**
  - Se `catalog` for `None` ou não encontrar `TileSlice` para o tile, desenha um polígono/placeholder colorido translúcido respeitando `scale`, `offset_x`, `offset_y`, `anchor` e `autotile_mask` (facilitando testes e mapas ainda sem sprites).
- **Cache de `QPixmap`:**
  - Converte bytes RGBA obtidos via `core.asset_catalog.extract_tile_rgba(entry, tile_slice)` em `QImage(Format_RGBA8888)` / `QPixmap` preservando canal alfa, com cache em memória invalidado ao chamar `set_asset_catalog(...)`.

### 3.3 Grade Hexagonal (`G`)
- Propriedade `show_grid: bool` (padrão `True`).
- Método público `set_show_grid(visible: bool)` e `toggle_grid() -> bool`.
- Atalho `G` em `keyPressEvent` (ou `QAction` em `EditorMainWindow`) alterna a grade e emite `grid_visibility_changed(bool)`.
- Desenha o contorno de cada hexágono `(q, r)` dentro dos limites `[0..width-1] x [0..height-1]` (ou região visível) usando `core.hex_math.hex_corners(...)`.

### 3.4 API Pública e Sinais Qt (contrato para `008`)
- Métodos:
  - `set_map(map_data: MapData | None)`
  - `set_asset_catalog(catalog: AssetCatalog | None)`
  - `set_show_grid(visible: bool)` / `toggle_grid() -> bool`
  - `set_zoom(zoom: float, anchor: QPointF | None = None)` / `set_pan(pan_x: float, pan_y: float)` / `reset_camera()`
  - `screen_to_hex(sx: float, sy: float) -> tuple[int, int]`
  - `hex_to_screen(q: int, r: int) -> QPointF`
  - `get_render_order(layer: MapLayer) -> list[tuple[tuple[int, int], PlacedTile]]` *(ou helper puro público para inspeção sem tocar em `_privados`)*
- Sinais Qt:
  - `hovered_hex_changed(object)` — emite `(q, r)` ao mudar a célula sob o cursor ou `None` ao sair do canvas.
  - `hex_pressed(int, int, int)` — emite `(q, r, qt_mouse_button)` para clique sem pan.
  - `hex_moved(int, int, int)` — emite `(q, r, qt_mouse_buttons)` durante arraste sem pan.
  - `hex_released(int, int, int)` — emite `(q, r, qt_mouse_button)` ao soltar sem pan.
  - `grid_visibility_changed(bool)` — emitido ao ligar/desligar a grade.
  - `camera_changed(float, float, float)` — emitido ao alterar `(zoom, pan_x, pan_y)`.

## 4. Integração em `editor/app.py`
- Substituir o `QLabel("Canvas hexagonal (em breve)")` por `self.canvas = HexMapCanvas(self)` e defini-lo como `centralWidget`.
- Expor `self.canvas` na `EditorMainWindow` para que testes de UI e a mudança `008` possam acessá-lo diretamente.
- Garantir que `python -m editor` continue abrindo e fechando limpo mesmo sem mapa ou catálogo carregado.
