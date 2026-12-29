# Critérios de Aceite — `010` Controle de Escala/Offset por Elemento (estilo Inkarnate)

## 1. Domínio (`core/`)
- [ ] Não há nenhuma importação de `PySide6`, `PyQt*` ou `editor` em `core/`.
- [ ] A validação de `scale` respeita os limites de `schemas/map.schema.json` (`0.25 <= scale <= 4.0`).
- [ ] `offset_x` e `offset_y` aceitam valores numéricos positivos, negativos e zero (`float`).
- [ ] Ao transformar um `PlacedTile`, os demais campos (`tileset_id`, `tile_id`, `asset_kind`, `asset_file`, `tile_index`, `autotile_mask`, `anchor`) são preservados integralmente.
- [ ] Resetar transformação restaura exatamente `scale = 1.0`, `offset_x = 0.0`, `offset_y = 0.0`.
- [ ] Tentar transformar um tile em camada com `layer.locked == True` é bloqueado (levanta `PermissionError` ou não altera o mapa nem empilha histórico).
- [ ] Tentar transformar uma coordenada sem tile na camada é tratado como *no-op* sem erro nem entrada no `UndoRedoStack`.
- [ ] Aplicar exatamente a mesma transformação atual (*no-op*) não cria entrada no `UndoRedoStack`.
- [ ] O mapa resultante continua válido perante `schemas/map.schema.json` após salvar/carregar em JSON.

## 2. Seleção e Destaque no Canvas (`editor/canvas.py`)
- [ ] Existe uma ferramenta **Selecionar / Transformar** acessível na toolbar superior com tooltip e atalho `V`.
- [ ] Clicar em um hexágono que possui um tile na camada ativa seleciona o elemento.
- [ ] O elemento selecionado recebe destaque visual sutil no canvas sem distorcer a arte do tile.
- [ ] Clicar em um hexágono vazio limpa a seleção e oculta/limpa o inspetor contextual.

## 3. Painel/Inspetor Contextual (`editor/app.py`)
- [ ] Quando nenhum elemento está selecionado, o painel/inspetor compacto não polui a tela (permanece oculto ou recolhido).
- [ ] Quando um elemento é selecionado, o inspetor exibe controles para:
  - `scale` (slider + `QDoubleSpinBox`, faixa `0.5`–`3.0`, passo `0.05` ou `0.1`),
  - `offset_x` (campo numérico e/ou slider compacto),
  - `offset_y` (campo numérico e/ou slider compacto),
  - botão **Resetar transformação**.
- [ ] Quando a camada ativa está travada (`layer.locked == True`), os controles de edição e reset ficam desabilitados e nenhuma alteração é aplicada.

## 4. Preview em Tempo Real e Undo/Redo Transacional
- [ ] Alterar `scale`, `offset_x` ou `offset_y` atualiza a renderização do `HexMapCanvas` em tempo real, preservando *Y-sorting* e âncora `bottom_center`.
- [ ] Arrastar o slider gera **apenas 1 entrada** no `UndoRedoStack` ao finalizar a interação (soltar o slider).
- [ ] `Ctrl+Z` reverte o ajuste inteiro de uma só vez e `Ctrl+Y` reaplica.
- [ ] Clicar em **Resetar transformação** gera **1 única entrada** no `UndoRedoStack` (quando havia alteração em relação ao padrão) e permite `Ctrl+Z`/`Ctrl+Y`.

## 5. Verificação Automática
- [ ] `python scripts/verify_all.py` passa com código de saída `0` (incluindo `check_architecture.py`, testes unitários, testes UI com `pytest-qt` e smoke test).
