# Plano de Testes — `007`: Canvas Hexagonal Interativo (`editor/canvas.py`)

Todos os testes devem seguir `AGENTS.md`: **sem mocks do alvo** e **sem chamar métodos `_privados`** para pular interação real da UI.

## 1. Testes Unitários (`tests/unit/test_canvas_math.py`)
Validam funções puras e lógica determinística do módulo `editor/canvas.py` (sem precisar exibir janela):
1. **Conversões de câmera (`world_to_screen` / `screen_to_world`):** round-trip exato com diferentes valores de `zoom` e `pan_x`/`pan_y`.
2. **Projeção isométrica (`iso_y_scale=0.70`):** `screen_to_hex` e `hex_to_screen` preservam consistência com `core.hex_math` em `pointy_top` e `flat_top`.
3. **Zoom centrado no cursor:** ao aplicar `zoom` com `anchor` em um ponto de tela arbitrário, `screen_to_world(anchor)` permanece inalterado (tolerância `1e-6`), e valores fora da faixa são clampados em `[MIN_ZOOM, MAX_ZOOM]`.
4. **Cálculo de retângulo de tile (escala 3D, offset e âncora):**
   - `scale=1.3` gera largura e altura `1.3x` maiores que `scale=1.0`.
   - `anchor="bottom_center"` posiciona a base do retângulo em `(cx + offset_x, cy + offset_y)`.
   - `anchor="center"` centraliza o retângulo em `(cx + offset_x, cy + offset_y)`.
5. ***Y-Sorting*:** em uma camada `objects` contendo tiles em linhas diferentes e com `offset_y` distinto, `get_render_order` retorna primeiro os de menor `anchor_y` (mais acima/atrás na tela) e por último os de maior `anchor_y` (mais abaixo/frente).

## 2. Testes de Interface Real (`tests/ui/test_canvas_ui.py` com `pytest-qt`)
Abrem `EditorMainWindow()` real via `qtbot`:
1. **Integração na janela principal:** `window.centralWidget()` é instância de `HexMapCanvas` (`window.canvas`).
2. **Renderização com N camadas, visibilidade e opacidade:**
   - Carrega `MapData` com camadas visíveis, oculta (`visible=False`) e semitransparente (`opacity=0.5`) e verifica que `canvas.grab()` renderiza sem erro e reflete mudança visual ao alterar visibilidade/opacidade.
3. **Sprites PNG RGBA reais:** carrega `AssetCatalog` temporário com PNG RGBA com transparência real, posiciona um `PlacedTile` em `objects` com `scale=1.3` e `anchor="bottom_center"` e confirma renderização sem erro via `canvas.grab()`.
4. **Toggle de grade com atalho `G`:** pressiona `Qt.Key.Key_G` via `qtbot.keyClick`, verifica alternância de `canvas.show_grid` e emissão do sinal `grid_visibility_changed`.
5. **Zoom com roda do mouse:** envia `QWheelEvent` real no canvas com `qtbot`, confirma mudança de `zoom` e emissão de `camera_changed`, além do clamp nos limites mínimo/máximo.
6. **Pan com botão do meio e `Espaço` + arraste esquerdo:** envia `mousePress`/`mouseMove`/`mouseRelease` reais com `qtbot`, confirma deslocamento de `pan_x`/`pan_y` e emissão de `camera_changed`.
7. **Sinal de célula sob o cursor (`hovered_hex_changed`):** move o mouse sobre o canvas e verifica emissão de `(q, r)` compatível com `canvas.screen_to_hex(...)`.

## 3. Verificação Final Obrigatória
Executar via `.venv\Scripts\python.exe`:
```powershell
.venv\Scripts\python.exe scripts/verify_all.py
```
Deve concluir com código de saída `0` (arquitetura, lint/typecheck, testes unitários, testes de UI e smoke test `python -m editor`).
