# Arquitetura — `hex_map_editor`

## 1. Visão Geral e Camadas
O projeto é dividido em duas camadas principais com fronteira estrita:

- **`core/`** — domínio puro em Python 3.12 (sem GUI).
  - Geometria hexagonal e projeção levemente isométrica.
  - Modelo de mapa com N camadas dinâmicas e validação via JSON Schema.
  - Catálogo de tiles fixos (PNG RGBA) e autotiles hexagonais (bitmask de 6 vizinhos).
  - Histórico transacional (`UndoRedoStack`).
  - **Restrição:** proibido importar `PySide6`, `PyQt*` ou `editor`.

- **`editor/`** — interface visual enxuta em **PySide6**.
  - Consome `core/` para renderizar e manipular mapas.
  - Organizada em:
    - **Toolbar superior** com ícones e tooltips.
    - **Barra lateral esquerda única** com seções colapsáveis/redimensionáveis: **Paleta Unificada**, **Camadas** e **Minimapa**.
    - **Canvas hexagonal interativo** com grade (`G`), zoom e pan.

## 2. Coordenadas e Projeção Levemente Isométrica
- As células da grade usam coordenadas **axial/offset** `(q, r)`.
- A conversão para pixel `(x, y)` aplica achatamento no eixo Y controlado por `iso_y_scale`:
  - Valor padrão: **`0.70`**
  - Faixa sugerida: **`0.65`–`0.75`**
- O hit-test (pixel → hex) inverte a projeção levando em conta `iso_y_scale`, zoom e pan do canvas.
- Orientações suportadas no schema: `pointy_top` e `flat_top`.

## 3. Autotiles Hexagonais (6 Vizinhos) e Tiles Fixos
- Cada hexágono possui exatamente **6 vizinhos diretos**.
- O bitmask de um autotile codifica quais dos 6 vizinhos compartilham o mesmo terreno (bits `0..5`).
- Ao pintar ou apagar uma célula, apenas a própria célula e seus vizinhos diretos têm o bitmask recalculado.
- **Tiles fixos** usam imagens **PNG RGBA com transparência real** e não recalculam vizinhança.
- Na **Paleta Unificada**, cada terreno de autotile aparece como **1 ícone representante** no topo, e os tiles fixos aparecem logo abaixo.

## 4. Balde (*Flood Fill*) em Lote
- A ferramenta de balde (`F`) percorre e preenche toda a região conectada na matriz em memória **antes** de recalcular bitmasks.
- Após o preenchimento em lote, recalcula-se o bitmask apenas das células preenchidas e de suas bordas vizinhas.
- Toda a operação é registrada como **uma única entrada** no `UndoRedoStack`, garantindo `Ctrl+Z` / `Ctrl+Y` instantâneo e consistente.

## 5. Formato de Mapa (`schemas/map.schema.json`)
O arquivo de mapa é um JSON validado contra **JSON Schema Draft 2020-12** contendo:
- Metadados: `schema_version`, `name`, `width`, `height`, `hex_size`, `iso_y_scale`, `orientation`.
- `layers`: lista dinâmica de **N camadas** (sem limite fixo), cada uma com `id`, `name`, `visible`, `opacity`, `locked`, `z_index` e `tiles`.
- `tilesets`: catálogo de definições de terrenos autotile e tiles fixos PNG RGBA.
