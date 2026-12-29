# Critérios de Aceite — `007`: Canvas Hexagonal Interativo (`editor/canvas.py`)

## Arquitetura e Fronteiras
- [ ] `core/` permanece inalterado e livre de imports de `PySide6`, `PyQt*` ou `editor`.
- [ ] `editor/canvas.py` reutiliza `core/hex_math.py`, `core/map_model.py`, `core/asset_catalog.py` e `core/autotile.py` sem reimplementar geometria axial ou cálculo de bitmask.
- [ ] `scripts/check_architecture.py` e `scripts/verify_all.py` passam com código de saída `0`.

## Renderização, Camadas e Transparência
- [ ] `HexMapCanvas` renderiza todas as **N camadas** do `MapData` ordenadas por `z_index`.
- [ ] Camadas com `visible=False` não são renderizadas.
- [ ] Camadas com `0.0 < opacity < 1.0` são compostas com transparência real via `QPainter.setOpacity` preservando o canal alfa de sprites PNG RGBA.

## Projeção Isométrica, Escala 3D, Âncora e *Y-Sorting*
- [ ] Toda conversão tela ↔ mundo ↔ `(q, r)` respeita `map_data.iso_y_scale` (padrão `0.70`), `hex_size` e `orientation`.
- [ ] Instâncias com `scale > 1.0` (ex.: `1.3`) são desenhadas maiores que o hexágono correspondente.
- [ ] `offset_x`, `offset_y` e `anchor` (`"center"` e `"bottom_center"`) posicionam o retângulo de desenho corretamente.
- [ ] Dentro das camadas de objetos/alados, os elementos são desenhados em ordem vertical crescente da âncora (*Y-sorting*), garantindo que objetos mais abaixo na tela fiquem sobrepostos aos de trás.

## Grade, Zoom e Pan
- [ ] A grade hexagonal é desenhada a partir de `core.hex_math.hex_corners()` e pode ser ligada/desligada via `toggle_grid()` ou atalho `G`, emitindo `grid_visibility_changed`.
- [ ] O zoom via roda do mouse respeita os limites mínimo e máximo seguros (`0.25`–`4.0`) e mantém a coordenada de mundo sob o cursor fixa.
- [ ] O pan funciona com arraste do botão do meio do mouse e com `Espaço` + arraste do botão esquerdo, emitindo `camera_changed`.

## Integração e Contrato para `008`
- [ ] `EditorMainWindow` em `editor/app.py` exibe `HexMapCanvas` como widget central (`self.canvas`).
- [ ] Os sinais `hovered_hex_changed`, `hex_pressed`, `hex_moved`, `hex_released`, `grid_visibility_changed` e `camera_changed` são emitidos corretamente via interação real na UI.
- [ ] Smoke test `python -m editor` sobe sem erro e fecha limpo.
