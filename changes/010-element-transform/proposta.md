# Proposta — `010` Controle de Escala/Offset por Elemento (estilo Inkarnate)

## 1. Objetivo
Implementar a inspeção e o ajuste fino individual de **`scale`**, **`offset_x`** e **`offset_y`** para qualquer elemento/objeto já colocado no mapa (especialmente nas camadas `objects`, `overhead` ou qualquer camada ativa desbloqueada), com:
- ferramenta de seleção no canvas (atalho `V` ou `S`, a definir na toolbar com tooltip claro),
- painel/inspetor compacto e contextual na UI (sem poluir a tela quando nada estiver selecionado),
- preview em tempo real respeitando *Y-sorting* e âncora `bottom_center`,
- registro transacional de **1 única entrada** no `UndoRedoStack` (`core/history.py`) ao finalizar cada interação,
- respeito estrito a `layer.locked`.

## 2. Escopo

### Entra nesta mudança
- **Domínio puro (`core/`)**:
  - Função/helper puro (em `core/map_model.py` ou módulo auxiliar puro `core/transform.py` — mantendo fronteira `core/` sem Qt) para:
    - validar/normalizar `scale` dentro dos limites do schema (`schemas/map.schema.json`: `0.25`–`4.0`; faixa recomendada na UI: `0.5`–`3.0` com passo `0.05` ou `0.1`),
    - normalizar `offset_x` e `offset_y` (`float`, padrão `0.0`),
    - criar comando/transação reversível (`LayerTilesCommand` / `TileChange` via `core/history.py`) alterando apenas os metadados de transformação da instância selecionada sem perder `tileset_id`, `tile_id`, `asset_kind`, `asset_file`, `tile_index`, `autotile_mask` ou `anchor`,
    - aplicar reset para `(scale=1.0, offset_x=0.0, offset_y=0.0)`,
    - recusar alteração (`PermissionError` ou no-op) quando `layer.locked` for `True`.
- **Interface (`editor/canvas.py` e `editor/app.py`)**:
  - Nova ferramenta **Selecionar / Transformar** (`select` / `transform`) acessível via toolbar superior (tooltip e atalho `V`).
  - Clique em um hexágono com tile na camada ativa seleciona esse elemento e exibe um **destaque visual sutil** no canvas.
  - Clique em célula vazia ou troca de camada limpa (ou atualiza) a seleção contextualmente.
  - **Painel/inspetor compacto e contextual** (ex.: `ElementTransformPanel` ou dock/widget lateral compacto):
    - permanece oculto ou recolhido/inativo quando nenhum elemento está selecionado,
    - exibe as coordenadas `(q, r)` e camada do elemento selecionado,
    - **`scale`**: slider + `QDoubleSpinBox` (`0.5`–`3.0`, passo `0.05` ou `0.1`, dentro do limite `0.25`–`4.0` de `schemas/map.schema.json`),
    - **`offset_x`** e **`offset_y`**: controles numéricos (`QDoubleSpinBox` e/ou sliders compactos),
    - botão **Resetar transformação** (`scale=1.0`, `offset_x=0.0`, `offset_y=0.0`),
    - controles desabilitados quando `layer.locked` for `True`.
  - **Preview em tempo real + Undo/Redo transacional**:
    - enquanto o usuário arrasta o slider ou ajusta os campos, o `HexMapCanvas` repinta imediatamente respeitando *Y-sorting* e âncora `bottom_center`,
    - ao iniciar o ajuste (ex.: `sliderPressed` ou início de edição), captura-se o estado `before`,
    - ao finalizar a interação (`sliderReleased` ou `editingFinished` / botão de reset), grava-se **1 única entrada** (`LayerTilesCommand`) no `UndoRedoStack`, de modo que `Ctrl+Z` reverta todo o ajuste de uma só vez e `Ctrl+Y` reaplique.
- **Testes**:
  - Testes unitários em `tests/unit/test_element_transform.py`.
  - Testes de interface real com `pytest-qt` em `tests/ui/test_element_transform_ui.py` abrindo `EditorMainWindow()` real.

### Fora de escopo
- Paleta em abas responsiva (`011`).
- Painel completo de camadas, árvore de mapas e minimapa (`012`).
- Seleção múltipla, copiar e colar região (`013`).
- Gerador de tiles e autotiles (`014`).
- Exportação JSON/PNG e polimento final (`015`).
- Qualquer lógica de `runtime/`, `pygame-ce`, colisão, eventos ou variáveis de jogo.

## 3. Fronteira Arquitetural
- `core/` continua 100% puro (sem importar `PySide6`, `PyQt*` ou `editor`).
- `editor/canvas.py` e `editor/app.py` consomem os helpers de `core/` e o `UndoRedoStack` existente em `core/history.py`.
- A renderização existente com `scale`, `offset_x`, `offset_y`, `anchor="bottom_center"` e *Y-sorting* em `editor/canvas.py` é reaproveitada.
- Validado automaticamente por `scripts/check_architecture.py` dentro de `scripts/verify_all.py`.

## 4. Contrato Técnico Sugerido
- Helper puro de transformação (em `core/map_model.py` ou `core/transform.py`):
  - `validate_transform(scale: float, offset_x: float, offset_y: float) -> tuple[float, float, float]`
  - `apply_tile_transform(layer: MapLayer, coord: AxialCoord, *, scale: float, offset_x: float, offset_y: float, history: UndoRedoStack | None = None) -> LayerTilesCommand | None`
  - `reset_tile_transform(layer: MapLayer, coord: AxialCoord, history: UndoRedoStack | None = None) -> LayerTilesCommand | None`
- Regra de *no-op*: se `(scale, offset_x, offset_y)` forem idênticos aos atuais, não empilhar entrada vazia no `UndoRedoStack`.
- Regra de transação: o preview na UI altera o tile em memória (ou via estado temporário) e, no *commit*, cria **um único** `LayerTilesCommand` com `before` = estado inicial antes do arraste e `after` = estado final ao soltar.
