# Critérios de Aceite — `012` Barra Lateral Esquerda: Camadas, Árvore de Mapas e Minimapa

1. **Integração na barra lateral esquerda (seções colapsáveis/redimensionáveis):**
   - `EditorMainWindow()` remove os placeholders `"Camadas (em breve)"` e `"Minimapa (em breve)"`.
   - A `sidebar_dock` exibe `AssetPaletteWidget`, `LayersPanel`, `MapTreePanel` e `MinimapWidget` organizados em seções que podem ser **recolhidas/expandidas** e **redimensionadas** (via `QSplitter` vertical), mantendo `ElementTransformInspector` funcional.

2. **Painel de Camadas (`editor/layers_panel.py`):**
   - Exibe as **4 camadas padrão** (`ground`, `ground_decor`, `objects`, `overhead`) ao criar um novo mapa, mais quaisquer **N camadas extras** presentes em `map_data.layers`.
   - Permite **selecionar a camada ativa** para pintura (sincronizando `window.active_layer_id`).
   - Cada camada possui controle de **visibilidade** (atualiza `layer.visible` e redesenha `HexMapCanvas` e `MinimapWidget`).
   - Cada camada possui controle de **trava** (atualiza `layer.locked`, impedindo pintura/borracha/balde e edição de transformação na camada travada).
   - Cada camada possui controle de **opacidade** (`0%`–`100%`, mapeado para `0.0`–`1.0` em `layer.opacity`), atualizando o `HexMapCanvas` em tempo real.
   - Permite **adicionar**, **remover**, **renomear** e **reordenar** (subir/descer) camadas usando exclusivamente `core/map_model.py`, mantendo `z_index` consistente e refletindo imediatamente na ordem de renderização do `HexMapCanvas`.
   - Impede remover a última camada restante do mapa.

3. **Árvore de Mapas (`editor/map_tree_panel.py`):**
   - Exibe corretamente a hierarquia pai/filho (`parent_id` e `order`) de `core/project_model.py`.
   - Suporta **criar mapa raiz**, **criar submapa (filho)**, **renomear**, **duplicar**, **excluir** e **reordenar/mover** mapas.
   - Respeita consistência de `parent_id`/`order` e **bloqueia ciclos** delegando a validação a `Project.move_map(...)`.
   - Clicar/selecionar um mapa na árvore troca o mapa ativo no `HexMapCanvas`, no `LayersPanel` e no `MinimapWidget`, preservando as alterações em memória de cada mapa.

4. **Minimapa clicável (`editor/minimap.py`):**
   - Renderiza uma visão reduzida do mapa ativo respeitando `iso_y_scale`, `orientation`, ordem de `z_index`, `layer.visible` e `layer.opacity`.
   - Desenha o **retângulo da viewport atual** correspondente à região visível do `HexMapCanvas` e o atualiza ao dar zoom ou pan (`camera_changed`).
   - **Clicar ou arrastar** no minimapa move/centraliza a câmera do `HexMapCanvas` na região correspondente do mundo.

5. **Pureza de `core/` e conformidade arquitetural:**
   - `core/` permanece 100% livre de imports de `PySide6`, `PyQt*` e `editor/`.
   - Nenhuma regra de negócio (reindexação de `z_index`, ciclos de árvore, projeção hexagonal) é duplicada na UI.
   - `python scripts/verify_all.py` passa com código de saída `0`.
