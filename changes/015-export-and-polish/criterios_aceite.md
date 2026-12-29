# Critérios de Aceite — Mudança `015`: Exportação JSON/PNG e Polimento Final de Toolbar/Atalhos

## 1. Exportação JSON Validada
- [ ] A exportação JSON reaproveita `core/map_model.py` (`save_map` / `validate_map_dict`) e produz arquivo UTF-8 válido contra `schemas/map.schema.json`.
- [ ] O arquivo exportado pode ser recarregado via `load_map()` preservando camadas, tiles, `scale`, `offset_x`, `offset_y`, `anchor`, `iso_y_scale` e `orientation`.
- [ ] Falhas de validação do schema ou de permissão/escrita no disco são tratadas com mensagem de erro clara para o usuário, sem crashar o editor.

## 2. Exportação PNG do Mapa Completo
- [ ] O PNG exportado renderiza o mapa completo (`width × height`), não apenas o recorte atual da viewport da câmera.
- [ ] Respeita todas as camadas com `visible=True` (ignora `visible=False`), `opacity`, `z_index`, `iso_y_scale`, `scale > 1.0`, `offset_x`/`offset_y`, `anchor` e *Y-sorting*.
- [ ] Quando **fundo transparente** está selecionado, o PNG é salvo em RGBA real com pixels externos/vazios possuindo `alpha == 0`.
- [ ] Quando **fundo sólido** está selecionado, o fundo do PNG é preenchido com a cor escolhida pelo usuário (`alpha == 255`).
- [ ] A opção **incluir grade hexagonal** controla efetivamente se a grade é desenhada ou omitida no PNG exportado.

## 3. Diálogo de Exportação (`editor/export_dialog.py`)
- [ ] Acessível pela toolbar e pelo menu `Arquivo` → `Exportar...` (`Ctrl+E`) em `EditorMainWindow()`.
- [ ] Permite escolher formato (`JSON` ou `PNG`), caminho de destino e opções de PNG (fundo transparente vs sólido com seletor de cor, incluir grade).
- [ ] Desabilita ou oculta opções exclusivas de PNG quando o formato `JSON` estiver selecionado.
- [ ] Impede confirmação sem caminho de destino válido.

## 4. Polimento Final de Toolbar e Atalhos
- [ ] Todas as ações da toolbar e menus em `editor/app.py` possuem textos e tooltips claros e consistentes.
- [ ] Atalhos obrigatórios funcionam e estão refletidos nos tooltips:
  - `B` — Pincel
  - `E` — Borracha
  - `F` — Balde
  - `G` — Grade
  - `Ctrl+Z` — Desfazer
  - `Ctrl+Y` — Refazer
  - `Ctrl+C` / `Ctrl+V` — Copiar / Colar
  - Conta-gotas

## 5. Qualidade e Arquitetura
- [ ] `core/` continua sem importar `PySide6`, `PyQt*` ou `editor`.
- [ ] `python scripts/verify_all.py` passa com código de saída `0`.
