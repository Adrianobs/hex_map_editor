# Plano de Testes — `012` Barra Lateral Esquerda: Camadas, Árvore de Mapas e Minimapa

> Regras obrigatórias:
> - Sem mocks do alvo do teste.
> - Proibido chamar métodos `_privados` para pular interação real da UI.
> - Testes de UI abrem `EditorMainWindow()` real via `pytest-qt`.

## 1. Testes Unitários (`tests/unit/`)
- Caso seja criada lógica matemática auxiliar pura para cálculo de *bounding box* do minimapa ou conversão minimapa ↔ mundo em `editor/minimap.py` (sem Qt), testar em `tests/unit/test_minimap_math.py`:
  - Projeção proporcional com diferentes `iso_y_scale` (`0.65`, `0.70`, `0.75`) e orientações (`pointy_top`, `flat_top`).
  - Round-trip `world_to_minimap` ↔ `minimap_to_world` dentro de tolerância numérica.
  - Cálculo de `(pan_x, pan_y)` para centralizar um ponto de mundo na viewport do canvas com diferentes níveis de `zoom`.
- Confirmar que os testes unitários existentes de `core/map_model.py`, `core/project_model.py` e `core/hex_math.py` permanecem verdes.

## 2. Testes de Interface (`tests/ui/`)

### `tests/ui/test_layers_panel.py`
Usando `pytest-qt` com `EditorMainWindow()` real:
1. **Camadas padrão e extras:**
   - Verifica exibição inicial das 4 camadas padrão (`ground`, `ground_decor`, `objects`, `overhead`).
   - Adiciona uma camada extra pelo botão real da UI (ou via API do painel seguida de checagem visual) e confirma que passa a exibir 5 camadas com `z_index` reindexado (`0..4`).
2. **Seleção da camada ativa:**
   - Seleciona `objects` na lista e confirma `window.active_layer_id == "objects"`.
3. **Visibilidade, trava e opacidade:**
   - Desmarca checkbox de visibilidade e verifica `layer.visible is False`.
   - Alterna botão de cadeado e verifica `layer.locked is True` (e que tentar pintar no canvas nessa camada não altera `layer.tiles`).
   - Altera o slider de opacidade para `40` e verifica `pytest.approx(layer.opacity, abs=0.01) == 0.4`.
4. **Renomear, reordenar e remover:**
   - Renomeia uma camada e confirma atualização no modelo (`HexMap`) e no texto exibido.
   - Usa botões de subir/descer para reordenar camadas e confirma atualização de `z_index` em `window.map_data.layers`.
   - Remove a camada extra e confirma retorno a 4 camadas; verifica proteção contra remoção da última camada restante.

### `tests/ui/test_map_tree_panel.py`
Usando `pytest-qt` com `EditorMainWindow()` real:
1. **Hierarquia inicial e criação:**
   - Confirma exibição do mapa inicial raiz do `Project`.
   - Cria um novo mapa raiz e um submapa filho; confirma estrutura hierárquica no `QTreeWidget` e `parent_id` correto em `window.project`.
2. **Renomear, duplicar, reordenar e excluir:**
   - Renomeia um mapa e confirma atualização em `project` e no rótulo da árvore.
   - Duplica um mapa e confirma criação de novo nó com novo `id` e `order` normalizado.
   - Reordena/move um mapa e confirma atualização de `parent_id`/`order`; verifica que mover um ancestral para dentro de um descendente é bloqueado sem corromper a árvore.
   - Exclui um submapa e confirma remoção no modelo e na árvore.
3. **Troca de mapa ativo:**
   - Edita/adiciona tile ou camada no Mapa A, seleciona o Mapa B na árvore e confirma que `canvas.map_data`, `layers_panel` e `minimap_widget` passam a refletir o Mapa B.
   - Retorna ao Mapa A e confirma que as alterações em memória foram preservadas.

### `tests/ui/test_minimap.py`
Usando `pytest-qt` com `EditorMainWindow()` real:
1. **Renderização e viewport:**
   - Garante que `minimap_widget.grab()` renderiza imagem não nula com `iso_y_scale` aplicado e sem exceções (inclusive com camadas ocultas e opacidade reduzida).
   - Altera `canvas.set_zoom(...)` e `canvas.set_pan(...)` e confirma atualização do retângulo de viewport calculado pelo minimapa.
2. **Clique e arraste para mover câmera:**
   - Realiza `qtbot.mouseClick` em dois pontos distintos do minimapa e confirma que `canvas.pan_x` / `canvas.pan_y` mudam na direção esperada para centralizar a câmera na região clicada.
   - Realiza arraste (press → move → release) no minimapa e confirma atualização contínua da câmera do `HexMapCanvas`.

### Integração e Seções Colapsáveis (`tests/ui/test_sidebar_layout.py` ou dentro de `test_app_smoke.py`)
- Verifica ausência dos placeholders `"Camadas (em breve)"` e `"Minimapa (em breve)"`.
- Verifica que cada seção pode ser recolhida e expandida clicando no cabeçalho, ocultando/exibindo seu conteúdo sem erro.
- Verifica que o smoke test (`python -m editor`) continua subindo e fechando limpo.

## 3. Verificação Completa
- Executar `.venv\Scripts\python.exe scripts/verify_all.py` (incluindo `check_architecture.py`, linter, testes unitários e testes de UI com `pytest-qt`) e confirmar código de saída `0`.
