# Arquitetura — `hex_map_editor`

## 1. Visão Geral e Camadas
O projeto é dividido em duas camadas principais com fronteira estrita:

- **`core/`** — domínio puro em Python 3.12 (sem GUI).
  - Geometria hexagonal e projeção levemente isométrica (`core/hex_math.py`).
  - Modelo de mapa com 4 camadas semânticas padrão dentro de N camadas dinâmicas e validação via JSON Schema (`core/map_model.py`).
  - Árvore hierárquica de mapas do projeto (`core/project_model.py`).
  - Catálogo global de assets e fatiamento de spritesheets de altura infinita (`core/asset_catalog.py`).
  - Autotiles hexagonais por bitmask de 6 vizinhos (`core/autotile.py`).
  - Gerador de tiles e autotiles multi-tema (`core/asset_generator.py`).
  - Histórico transacional (`UndoRedoStack`).
  - **Restrição:** proibido importar `PySide6`, `PyQt*` ou `editor`.

- **`editor/`** — interface visual enxuta em **PySide6**.
  - Consome `core/` para renderizar e manipular mapas.
  - Organizada em:
    - **Toolbar superior** com ícones e tooltips.
    - **Barra lateral esquerda única** com seções colapsáveis/redimensionáveis: **Paleta em Abas Responsiva (`Autotiles` / `Tiles`)**, **Camadas**, **Árvore de Mapas** e **Minimapa**.
    - **Canvas hexagonal interativo** com *Y-sorting*, escala 3D, grade (`G`), zoom e pan.

## 2. Coordenadas e Projeção Levemente Isométrica
- As células da grade usam coordenadas **axial/offset** `(q, r)`.
- A conversão para pixel `(x, y)` aplica achatamento no eixo Y controlado por `iso_y_scale`:
  - Valor padrão: **`0.70`**
  - Faixa sugerida: **`0.65`–`0.75`**
- O hit-test (pixel → hex) inverte a projeção levando em conta `iso_y_scale`, zoom e pan do canvas.
- Orientações suportadas no schema: `pointy_top` e `flat_top`.

## 3. 4 Camadas Padrão (com Suporte Dinâmico a N Camadas)
Todo novo mapa nasce com **4 camadas semânticas** pré-configuradas (podendo adicionar, remover e reordenar mais camadas dinamicamente):
1. `ground` (**Chão**) — terrenos base e autotiles.
2. `ground_decor` (**Decoração de Chão**) — caminhos, pedrinhas, grama baixa, rachaduras.
3. `objects` (**Objetos**) — árvores, casas, montanhas, props (suporta escala > `1.0` e *Y-sorting*).
4. `overhead` (**Alados / Aéreo**) — pássaros voando sobre castelos, nuvens, copas altas.

Assim, um único hexágono `(q, r)` pode conter simultaneamente chão, decoração, objeto e elemento alado.

## 4. Escala 3D, Offset e *Y-Sorting* (estilo Inkarnate)
- Cada instância colocada no mapa (especialmente em `objects` e `overhead`) suporta metadados opcionais:
  - `scale` (padrão `1.0`, ex.: `0.25`–`4.0` para montanhas ou castelos ultrapassarem o tamanho do tile).
  - `offset_x` / `offset_y` (padrão `0.0`).
  - `anchor`: `"center"` para chão e `"bottom_center"` para objetos.
- Na renderização, elementos de `objects` e `overhead` são ordenados por **Y-sorting** (posição vertical da âncora na base) para garantir profundidade visual correta.
- Escala e offset podem ser ajustados individualmente por elemento no editor, com histórico no `UndoRedoStack`.

## 5. Autotiles Hexagonais (6 Vizinhos) e Tiles Fixos
- Cada hexágono possui exatamente **6 vizinhos diretos**.
- O bitmask de um autotile codifica quais dos 6 vizinhos compartilham o mesmo terreno (bits `0..5`).
- **Chão**, **florestas** e **regiões montanhosas** funcionam como **autotiles hexagonais**.
- Ao pintar ou apagar uma célula, apenas a própria célula e seus vizinhos diretos têm o bitmask recalculado.
- **Tiles fixos** usam imagens **PNG RGBA com transparência real** e não recalculam vizinhança.

## 6. Assets Globais e Spritesheets de Altura Infinita
- Todos os assets ficam em pastas globais disponíveis automaticamente para **todos os mapas do projeto**:
  - `assets/autotiles/` — arquivos de autotiles hexagonais.
  - `assets/tiles/` — tilesets/spritesheets estilo RPG Maker e objetos avulsos.
- Os arquivos são ordenados automaticamente **por ordem alfabética do nome**.
- **Spritesheets de altura infinita:** seguem grade com **largura fixa** (`N` colunas × `tile_width` px) e **altura vertical ilimitada**.
- O fatiador ignora células 100% transparentes quando configurado e preserva a ordem de leitura (esquerda → direita, cima → baixo), identificando cada recorte por `tile_index`.

## 7. Paleta em Abas Responsiva (`Autotiles` / `Tiles`)
- Na barra lateral esquerda, a paleta possui **duas abas**:
  - **Aba `Autotiles`**: exibe todos os autotiles de `assets/autotiles/` em ordem alfabética.
  - **Aba `Tiles`**: exibe todos os tiles de `assets/tiles/` (incluindo recortes de spritesheets de altura infinita) em ordem alfabética de arquivo.
- **Layout responsivo (`FlowGrid`):** ao alargar a barra lateral, mais tiles aparecem lado a lado; ao estreitar, menos tiles por linha. A **rolagem é exclusivamente vertical** (`HorizontalScrollBarAlwaysOff`).

## 8. Árvore de Mapas do Projeto (`project.json` + `maps/`)
- O projeto mantém uma **árvore hierárquica de mapas** estilo RPG Maker (`project.json` validado por `schemas/project.schema.json` + arquivos de mapa em `maps/`).
- Permite criar, renomear, duplicar, remover e aninhar mapas-filhos (ex.: `Mundo` → `Continente Norte` → `Vila` → `Taverna`).

## 9. Gerador Integrado de Tiles e Autotiles Multi-Tema (`core/asset_generator.py`)
- Módulo em `core/asset_generator.py` (com diálogo integrado na UI) para gerar PNGs RGBA com transparência real diretamente em `assets/tiles/` e `assets/autotiles/`.
- Suporta ambientes **externos e internos** e múltiplos temas via presets/parâmetros extensíveis:
  - Medieval, Contemporâneo, Baixa Fantasia, Alta Fantasia, Futurista / Sci-Fi e Steampunk.

## 10. Balde (*Flood Fill*) em Lote
- A ferramenta de balde (`F`) percorre e preenche toda a região conectada na matriz em memória **antes** de recalcular bitmasks.
- Após o preenchimento em lote, recalcula-se o bitmask apenas das células preenchidas e de suas bordas vizinhas.
- Toda a operação é registrada como **uma única entrada** no `UndoRedoStack`, garantindo `Ctrl+Z` / `Ctrl+Y` instantâneo e consistente.

## 11. Schemas de Dados
- **`schemas/map.schema.json`** (JSON Schema Draft 2020-12):
  - Metadados: `schema_version`, `name`, `width`, `height`, `hex_size`, `iso_y_scale`, `orientation`.
  - `layers`: lista dinâmica de **N camadas** (iniciando com as 4 camadas padrão), cada uma com `id`, `name`, `visible`, `opacity`, `locked`, `z_index` e `tiles`.
  - `placed_tile`: suporta `autotile_mask`, `scale`, `offset_x`, `offset_y`, `anchor`, `asset_kind`, `asset_file` e `tile_index`.
  - `tilesets`: catálogo de definições de terrenos autotile e tiles fixos PNG RGBA.
- **`schemas/project.schema.json`** (JSON Schema Draft 2020-12):
  - Metadados do projeto e árvore hierárquica `maps` com `id`, `name`, `file`, `parent_id`, `children` e `order`.
