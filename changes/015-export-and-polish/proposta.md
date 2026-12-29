# Proposta — Mudança `015`: Exportação JSON/PNG e Polimento Final de Toolbar/Atalhos

## 1. Contexto e Objetivo
Com o editor hexagonal completo até a mudança `014` (geometria isométrica, camadas dinâmicas, árvore de mapas, catálogo global, autotiles, ferramentas de edição, balde em lote, inspetor de escala/offset, paleta responsiva, minimapa, copiar/colar e gerador multi-tema), a mudança `015` fecha o backlog v1 entregando:

1. **Exportação JSON validada** contra `schemas/map.schema.json`, reaproveitando `core/map_model.py` (`save_map` / `validate_map_dict`).
2. **Exportação PNG do mapa completo** (não apenas o recorte da viewport), com suporte a **fundo transparente (RGBA real)** ou **fundo sólido** (seletor de cor) e opção de incluir ou não a grade hexagonal.
3. **Diálogo de Exportação (`editor/export_dialog.py`)**, acessível pela toolbar e pelo menu `Arquivo` (`Exportar...` / `Ctrl+E`).
4. **Polimento final de Toolbar e Atalhos** em `editor/app.py`, garantindo consistência de ícones, tooltips, textos e atalhos obrigatórios.

## 2. Escopo e Fronteiras Arquiteturais

### `core/` (lógica pura, sem `PySide6`/`PyQt*`/`editor`)
- **Reaproveitamento de `core/map_model.py`**:
  - Utilizar `save_map(hex_map, path)` e `validate_map_dict(data)` existentes para serializar e validar o mapa ativo antes de gravar no disco.
  - Nenhum módulo novo é obrigatório em `core/`, mantendo o escopo pequeno e coeso.
  - Garantir que erros de validação (`jsonschema.ValidationError`) e erros de I/O/permissão (`OSError`, `PermissionError`) sejam capturados e apresentados com mensagens claras na UI.

### `editor/` (PySide6, consome `core/`)
- **`editor/export_dialog.py`** (novo módulo):
  - `ExportDialog(QDialog)` com:
    - Seleção de formato: **JSON** ou **PNG**.
    - Campo de caminho de destino + botão `Procurar...` (`QFileDialog`).
    - Opções específicas de PNG (habilitadas apenas quando formato == `PNG`):
      - Checkbox/radio de **Fundo transparente (RGBA)** vs **Fundo sólido**.
      - Seletor de cor (`QColorDialog`) para fundo sólido (exibindo amostra da cor atual).
      - Checkbox **Incluir grade hexagonal**.
    - Validação de caminho preenchido e extensão coerente antes de confirmar.
  - Função/método auxiliar de renderização PNG do mapa completo (reaproveitando `HexMapCanvas` / lógica de renderização existente de `editor/canvas.py`):
    - Calcula o *bounding box* real de todas as células da grade `(width × height)` mais a extrapolação de tiles com `scale > 1.0`, `offset_x`/`offset_y` e `anchor`.
    - Cria `QImage(w, h, QImage.Format.Format_ARGB32)` preenchida com `Qt.GlobalColor.transparent` (se transparente) ou com a cor sólida escolhida.
    - Renderiza todas as camadas com `visible=True`, respeitando `opacity`, `z_index`, `iso_y_scale`, `scale`, `offset_x`, `offset_y`, `anchor` e *Y-sorting* (usando `YSORT_LAYER_IDS`).
    - Renderiza a grade hexagonal apenas se a opção `include_grid=True`.
    - Salva o arquivo PNG em disco verificando sucesso de escrita.
- **`editor/app.py`** (ajustes pontuais):
  - Adicionar menu `Arquivo` (se ausente) com ação `Exportar...` (`Ctrl+E`).
  - Adicionar botão `Exportar...` na toolbar superior.
  - Revisar ícones, tooltips e textos da toolbar e menus existentes.
  - Revisar e confirmar consistência de todos os atalhos obrigatórios:
    - `B` — Pincel
    - `E` — Borracha
    - `F` — Balde (*Flood Fill*)
    - `G` — Grade hexagonal
    - `Ctrl+Z` — Desfazer
    - `Ctrl+Y` — Refazer
    - `Ctrl+C` / `Ctrl+V` — Copiar / Colar
    - Conta-gotas (manter tooltip e atalho atual consistente)
  - Conectar `ExportDialog` ao mapa ativo (`self._map_data`) e catálogo de assets (`self._asset_catalog`), exibindo `QMessageBox` claro em caso de sucesso ou falha (validação de schema ou permissão de escrita).

## 3. Fora de Escopo
- Exportação em lote de múltiplos mapas do projeto (apenas o mapa ativo).
- Novos formatos de imagem (JPEG, WebP, SVG).
- Qualquer código de `runtime/`, `pygame-ce`, colisão ou lógica de jogo.
