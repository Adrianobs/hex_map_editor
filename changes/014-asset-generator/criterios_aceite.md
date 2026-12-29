# Critérios de Aceite — `014` Gerador de Tiles e Autotiles Multi-Tema

## Core (`core/asset_generator.py`)
- [ ] **CA-01 — Fronteira arquitetural:** `core/asset_generator.py` não importa `PySide6`, `PyQt*` nem `editor/` (validado por `scripts/check_architecture.py`).
- [ ] **CA-02 — 6 temas obrigatórios extensíveis:** Existem presets registrados para `medieval`, `contemporaneo`, `baixa_fantasia`, `alta_fantasia`, `futurista` e `steampunk`, acessíveis via estrutura extensível de presets/paletas.
- [ ] **CA-03 — Suporte a ambientes externos e internos:** Ambos os modos aceitam `externo` e `interno`, produzindo variações visuais distintas coerentes com o ambiente e o tema selecionado.
- [ ] **CA-04 — PNG RGBA com transparência real:** Tanto `tile` (spritesheet vertical) quanto `autotile` (6 vizinhos) geram imagens em modo `RGBA` contendo pixels com canal alfa `0` (transparência real) e pixels opacos (`alpha > 0`).
- [ ] **CA-05 — Compatibilidade com `core/asset_catalog.py`:**
  - Tiles fixos geram dimensões exatas `(cols * tile_width, rows * tile_height)` e são fatiáveis por `slice_spritesheet()`.
  - Autotiles de 6 vizinhos geram folha com 64 células (ex.: `8 * tile_width` × `8 * tile_height`, compatível com bitmasks `0..63` de `core/autotile.py`) e são fatiáveis por `slice_spritesheet()`.
- [ ] **CA-06 — Determinismo por `seed`:** Duas gerações com a mesma configuração e o mesmo `seed` produzem bytes RGBA idênticos; seeds diferentes produzem variação observável quando aplicável.
- [ ] **CA-07 — Sanitização e segurança de caminho:**
  - Nomes contendo `../`, `..\`, barras ou caracteres inválidos são sanitizados ou rejeitados sem jamais escapar de `assets/tiles/` ou `assets/autotiles/`.
  - `allow_overwrite=False` impede sobrescrita acidental de arquivo existente.
- [ ] **CA-08 — Destino correto por tipo:** `tile` salva em `assets/tiles/` e `autotile` salva em `assets/autotiles/`.

## Interface Gráfica (`editor/asset_generator_dialog.py` + `editor/app.py`)
- [ ] **CA-09 — Acesso pela UI principal:** `EditorMainWindow` expõe ação `"Gerar Asset..."` tanto na toolbar quanto no menu, abrindo `AssetGeneratorDialog`.
- [ ] **CA-10 — Controles obrigatórios:** O diálogo possui seletores/campos para tipo (`Autotile 6 vizinhos` / `Tile fixo / Spritesheet vertical`), ambiente (`Externo` / `Interno`), tema (os 6 temas), nome do arquivo, `tile_width`, `tile_height`, `cols`, `rows`, `seed`, botão **Pré-visualizar** e botão **Gerar e Salvar**.
- [ ] **CA-11 — Pré-visualização RGBA:** Clicar em **Pré-visualizar** exibe um pixmap não nulo correspondente à configuração atual antes de gravar qualquer arquivo em disco.
- [ ] **CA-12 — Gravação e recarregamento automático:** Clicar em **Gerar e Salvar** grava o PNG em `assets/tiles/` ou `assets/autotiles/` e recarrega automaticamente o catálogo e a paleta (`AssetPaletteWidget` / `refresh()`) em ordem alfabética.

## Qualidade e Verificação
- [ ] **CA-13 — Sem regressão:** `python scripts/verify_all.py` passa integralmente com código de saída `0`.
