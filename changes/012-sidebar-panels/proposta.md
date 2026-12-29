# Proposta — `012` Barra Lateral Esquerda: Camadas, Árvore de Mapas e Minimapa

## Contexto e Objetivo
Atualmente, a barra lateral esquerda de `EditorMainWindow` (`editor/app.py`) já possui a paleta em abas responsiva (`AssetPaletteWidget`, mudança `011`) e o inspetor de transformação (`ElementTransformInspector`, mudança `010`), mas ainda exibe dois placeholders (`"Camadas (em breve)"` e `"Minimapa (em breve)"`) e não oferece navegação visual da árvore de mapas do projeto.

O domínio já fornece todas as regras necessárias de forma pura:
- `core/map_model.py`: `HexMap` (com `layers`, `add_layer`, `remove_layer`, `rename_layer`, `reorder_layers`, `move_layer`, `get_layer`) e `MapLayer` (`id`, `name`, `visible`, `opacity`, `locked`, `z_index`).
- `core/project_model.py`: `Project` (`create_default`, `create_map`, `rename_map`, `duplicate_map`, `remove_map`, `move_map` com prevenção de ciclos e normalização de `order`, `get_node`, `get_children`, `load_node_map`, `save_node_map`) e `MapNode`.
- `core/hex_math.py`: `hex_to_pixel` e `hex_corners` com suporte a `iso_y_scale` e `orientation`.
- `editor/canvas.py`: `HexMapCanvas` já respeita `visible`, `opacity` e `z_index` na renderização e expõe `zoom`, `pan_x`, `pan_y`, `set_pan(...)`, `screen_to_world(...)`, `world_to_screen(...)` e o sinal `camera_changed(zoom, pan_x, pan_y)`.

O objetivo desta mudança é implementar e integrar na **barra lateral esquerda** de `EditorMainWindow` (em seções **colapsáveis e redimensionáveis**) três novos painéis visuais:
1. **`editor/layers_panel.py`** (`LayersPanel`)
2. **`editor/map_tree_panel.py`** (`MapTreePanel`)
3. **`editor/minimap.py`** (`MinimapWidget`)

## Escopo
### Incluído

#### 1. Painel de Camadas (`editor/layers_panel.py` — `LayersPanel`)
- Exibe todas as camadas do mapa ativo (`ground`, `ground_decor`, `objects`, `overhead` + quaisquer N camadas extras), ordenadas visualmente do topo (`z_index` maior) para a base (`z_index` menor), espelhando convenção padrão de editores 2D.
- **Controles por camada:**
  - **Seleção da camada ativa** para pintura (clicar na linha/nome da camada emite `active_layer_changed(str)` e destaca a linha).
  - **Visibilidade** (`QCheckBox` / ícone olho): alterna `layer.visible` e emite `layer_visibility_changed(layer_id, visible)` para atualizar o `HexMapCanvas` e o `MinimapWidget` imediatamente.
  - **Trava de edição** (`QToolButton` checkable / ícone cadeado): alterna `layer.locked`, emite `layer_lock_changed(layer_id, locked)` e atualiza o estado de edição (inclusive sincronizando `transform_inspector` quando o elemento selecionado estiver nessa camada).
  - **Opacidade** (`QSlider` `0`–`100`% + rótulo percentual compacto): atualiza `layer.opacity` (`0.0`–`1.0`) em tempo real e emite `layer_opacity_changed(layer_id, opacity)`.
- **Ações na barra do painel:**
  - **Adicionar camada** (`add_layer_button`): gera `id` único, chama `map_data.add_layer(...)` (com nome padrão ou informado) e atualiza a lista e o canvas.
  - **Remover camada** (`remove_layer_button`): chama `map_data.remove_layer(layer_id)`, impede deixar o mapa sem nenhuma camada (desabilita quando `len(layers) <= 1`), ajusta a camada ativa se a removida estava selecionada e emite `layers_changed()`.
  - **Renomear camada** (`rename_layer_button` ou edição explícita via diálogo): chama `map_data.rename_layer(layer_id, new_name)` validando nome não vazio e emite `layers_changed()`.
  - **Reordenar camadas** (`move_up_button` / `move_down_button`): chama `map_data.move_layer(layer_id, new_index)` atualizando `z_index` de forma consistente (reaproveitando `HexMap._reindex_layers`) e refletindo imediatamente no `HexMapCanvas` e no `MinimapWidget`.
- **Regras:** não duplica lógica de reindexação ou validação; consome exclusivamente a API de `core/map_model.py`.

#### 2. Árvore de Mapas estilo RPG Maker (`editor/map_tree_panel.py` — `MapTreePanel`)
- Exibe a hierarquia pai/filho de mapas de `core/project_model.py` (`Project`) usando `QTreeWidget` respeitando `parent_id` e `order`.
- **Ações disponíveis (barra compacta e/ou menu de contexto):**
  - **Criar mapa raiz** (`add_root_map_button`): chama `project.create_map(name, parent_id=None)`.
  - **Criar submapa (filho)** (`add_child_map_button`): chama `project.create_map(name, parent_id=selected_id)`.
  - **Renomear mapa** (`rename_map_button`): chama `project.rename_map(map_id, new_name)`.
  - **Duplicar mapa** (`duplicate_map_button`): chama `project.duplicate_map(map_id, include_children=..., project_dir=...)`.
  - **Excluir mapa** (`delete_map_button`): chama `project.remove_map(map_id, delete_files=..., project_dir=...)` (impede excluir se for o último mapa do projeto ou garante fallback seguro com mapa padrão se permitido).
  - **Reordenar / mover** (`move_up_button`, `move_down_button`, `indent_button` / `outdent_button` ou ação de mover para pai): chama `project.move_map(map_id, new_parent_id=..., order=...)`, delegando a prevenção de ciclos e a normalização de `order` ao `core/project_model.py` e exibindo mensagem clara ao usuário em caso de `ValueError`.
- **Sincronização com o editor:**
  - Clicar/selecionar um mapa na árvore emite `map_selected(map_id)`.
  - `EditorMainWindow` mantém um registro em memória de `HexMap` por `map_id` (e usa `project_dir` quando definido para carregar/salvar via `Project.load_node_map`/`save_node_map`).
  - Ao trocar o mapa ativo:
    - Atualiza `HexMapCanvas.set_map(...)`.
    - Atualiza `LayersPanel.set_map(...)` e garante uma camada ativa válida.
    - Atualiza `MinimapWidget.set_map(...)`.
    - Limpa histórico/seleção/traço ativo (via `set_map(...)` existente).
- **Regras:** nenhuma duplicação da árvore ou de regras de ciclo/ordem fora de `core/project_model.py`.

#### 3. Minimapa Clicável (`editor/minimap.py` — `MinimapWidget`)
- Renderiza uma visão reduzida do `HexMap` ativo dentro de uma área proporcional:
  - Calcula o *bounding box* do mapa no espaço de mundo usando `core/hex_math.py` (`hex_corners` / `hex_to_pixel`) respeitando `width`, `height`, `hex_size`, `iso_y_scale` e `orientation`.
  - Desenha o contorno/fundo da grade de tiles e os tiles presentes respeitando a ordem de `z_index`, `layer.visible` e `layer.opacity` (com cores determinísticas ou cores derivadas do tile, leves e rápidas para atualização em tempo real).
  - Desenha o **retângulo da viewport atual** do `HexMapCanvas` calculando os cantos visíveis via `canvas.screen_to_world(0, 0)` e `canvas.screen_to_world(w, h)`.
- **Interação direta:**
  - **Clicar ou arrastar** com o botão esquerdo sobre o minimapa converte a posição do cursor para coordenadas de mundo `(wx, wy)` e calcula o novo `(pan_x, pan_y)` para centralizar a câmera do `HexMapCanvas` naquela região:
    - `pan_x = canvas.width() / 2.0 - wx * canvas.zoom`
    - `pan_y = canvas.height() / 2.0 - wy * canvas.zoom`
  - Emite `pan_requested(float, float)` (ou `center_world_requested(float, float)`), conectado a `canvas.set_pan(...)` em `EditorMainWindow`.
- **Reatividade:**
  - Conecta-se a `canvas.camera_changed` para redesenhar o retângulo da viewport imediatamente ao dar zoom ou pan.
  - Redesenha quando o mapa ativo muda, quando camadas mudam (visibilidade, opacidade, ordem) ou quando tiles são editados/desfeitos/refeitos.
- **Regras:** reutiliza `core/hex_math.py` e `core/map_model.py` (sem recalcular trigonometria hexagonal na UI).

#### 4. Integração na Barra Lateral Esquerda (`editor/app.py`)
- Substitui os placeholders `QLabel("Camadas (em breve)")` e `QLabel("Minimapa (em breve)")`.
- Organiza a barra lateral esquerda (`sidebar_dock`) em **seções colapsáveis e redimensionáveis** (ex.: widget auxiliar leve `_CollapsibleSection` ou classe dedicada em `editor/sidebar.py` + `QSplitter(Qt.Orientation.Vertical)`):
  - **Paleta** (`AssetPaletteWidget` da mudança `011`)
  - **Camadas** (`LayersPanel`)
  - **Mapas** (`MapTreePanel`)
  - **Minimapa** (`MinimapWidget`)
  - **Transformação** (`ElementTransformInspector` da mudança `010`, exibido quando há elemento selecionado)
- Inicializa `EditorMainWindow` com um `Project.create_default(...)` válido em memória (mapa raiz inicial apontando para `self._map_data`).
- Expõe atributos públicos claros na `EditorMainWindow` para uso e testes reais:
  - `layers_panel: LayersPanel`
  - `map_tree_panel: MapTreePanel`
  - `minimap_widget: MinimapWidget` (com alias `minimap` se conveniente)
  - `project: Project`
  - `active_map_id: str`

### Fora de Escopo
- Não alterar lógica de domínio em `core/` (100% de pureza preservada; `core/map_model.py`, `core/project_model.py` e `core/hex_math.py` já expõem tudo o que é necessário).
- Não implementar seleção retangular, copiar/colar região (`013`).
- Não implementar gerador de assets multi-tema (`014`).
- Não implementar diálogos finais de exportação JSON/PNG (`015`).
- Sem `runtime/`, `pygame-ce`, colisão ou eventos de jogo.

## Fronteiras Arquiteturais
- `core/` **NUNCA** importa `PySide6`, `PyQt*` ou `editor`.
- `editor/layers_panel.py` consome apenas `core/map_model.py`.
- `editor/map_tree_panel.py` consome apenas `core/project_model.py`.
- `editor/minimap.py` consome apenas `core/hex_math.py` e `core/map_model.py`.
- `scripts/check_architecture.py` deve passar sem violações.

## Riscos e Mitigações
- **Risco:** barra lateral esquerda ficar apertada em janelas de `1280×720` com 4 seções.
  - **Mitigação:** usar `QSplitter` vertical combinado com cabeçalhos colapsáveis (clique no título recolhe/expande a seção), preservando espaço confortável para a paleta responsiva e mantendo cada painel utilizável com rolagem vertical própria.
- **Risco:** atualização do minimapa a cada movimento de pincel causar lentidão em mapas grandes.
  - **Mitigação:** renderização leve via polígonos/elipses simplificados por tile ou cache opcional do *bounding box* do mapa; o redesenho só ocorre em `update()` (coalisado pelo loop de eventos Qt).
- **Risco:** perda de edições ao trocar de mapa na árvore.
  - **Mitigação:** manter cada `HexMap` vivo no dicionário em memória da janela (indexado por `map_id`); se `project_dir` estiver ativo, salvar/carregar via API do `Project` somente quando apropriado, nunca descartando alterações em memória silenciosamente.
- **Risco:** excluir a camada ativa ou o mapa ativo deixar o editor em estado inconsistente.
  - **Mitigação:** impedir remoção da última camada/último mapa restante; ao remover o item ativo, selecionar automaticamente uma camada/mapa válido e sincronizar `HexMapCanvas`, `LayersPanel`, `MinimapWidget` e `transform_inspector`.
