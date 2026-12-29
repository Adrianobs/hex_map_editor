# Proposta — `014` Gerador de Tiles e Autotiles Multi-Tema (`core/asset_generator.py` + UI)

## 1. Contexto e Objetivo
O `hex_map_editor` já possui catálogo global de assets PNG RGBA (`core/asset_catalog.py`), autotiles hexagonais de 6 vizinhos (`core/autotile.py`) e paleta responsiva em abas `Autotiles` / `Tiles` (`editor/asset_palette.py`). Porém, o usuário ainda depende exclusivamente de ferramentas externas para produzir spritesheets verticais de tiles fixos e folhas de autotile com transparência real.

Esta mudança adiciona um **gerador procedural/assistido multi-tema** dividido em:
1. **`core/asset_generator.py`** (domínio puro, sem `PySide6`, `PyQt*` ou `editor/`), capaz de gerar imagens **PNG RGBA** determinísticas via `seed` nos 6 temas obrigatórios e em ambientes externos e internos.
2. **`editor/asset_generator_dialog.py`** (UI em `PySide6`), acessível pela toolbar/menu de `EditorMainWindow`, com pré-visualização RGBA antes de salvar e recarregamento automático do catálogo e da paleta em ordem alfabética.

## 2. Escopo Técnico

### 2.1 Camada `core/` (`core/asset_generator.py`)
- **Temas obrigatórios (`ThemeId` / presets extensíveis em dicionário):**
  1. `medieval` — Medieval
  2. `contemporaneo` — Contemporâneo
  3. `baixa_fantasia` — Baixa Fantasia
  4. `alta_fantasia` — Alta Fantasia
  5. `futurista` — Futurista / Sci-Fi
  6. `steampunk` — Steampunk
  - Cada tema é representado por um preset de paletas (primária, secundária, destaque, borda, sombra, props) e parâmetros visuais, permitindo adicionar novos temas sem alterar a lógica de geração.
- **Ambientes (`EnvironmentKind`):**
  - `externo`: grama, pedra, floresta, montanha, estrada, fachadas/props.
  - `interno`: pisos de madeira/laje/metal, paredes, tapetes, mobília/props.
- **Modos de geração (`AssetGenKind`):**
  1. `tile` (**Tiles fixos em spritesheet vertical**): gera uma `PIL.Image.Image` em modo `RGBA` de dimensões `(cols * tile_width, rows * tile_height)`, compatível com `slice_spritesheet()` de `core/asset_catalog.py`. Células usam transparência real onde não há geometria (ex.: props, copas, mobília, bordas arredondadas).
  2. `autotile` (**Autotiles de 6 vizinhos**): gera folha/spritesheet PNG RGBA compatível com `core/autotile.py` e `core/asset_catalog.py` (variações hexagonais para bitmask de 6 vizinhos `0..63`, por padrão em grade `8 × 8` = 64 células ou grade configurável de largura fixa e altura vertical dinâmica), com canal alfa real fora da máscara hexagonal e bordas conectáveis nas 6 direções (`BIT_EAST` .. `BIT_SOUTHEAST`).
- **Configuração e saída (`GenerationConfig` / `GeneratedAsset`):**
  - `kind`: `"tile"` | `"autotile"`
  - `environment`: `"externo"` | `"interno"`
  - `theme`: um dos 6 temas (extensível via registro de presets)
  - `filename`: nome desejado (sempre sanitizado para `.png`)
  - `tile_width`, `tile_height`: inteiros positivos (padrão `32`)
  - `cols`, `rows`: inteiros positivos (para `tile`; `autotile` pode usar padrão `8 × 8` = 64 máscaras)
  - `seed`: inteiro para geração determinística usando `random.Random(seed)`
- **Reprodutibilidade e segurança:**
  - `sanitize_asset_filename(raw_name: str) -> str`: remove separadores de diretório, `..`, caracteres inválidos para sistema de arquivos e garante extensão `.png` em nome seguro (rejeitando nomes vazios com `ValueError`).
  - `resolve_output_path(assets_root: Path, kind: AssetGenKind, raw_name: str, *, allow_overwrite: bool = False) -> Path`: salva exclusivamente dentro de `assets/tiles/` (para `tile`) ou `assets/autotiles/` (para `autotile`), garantindo contenção via `Path.resolve()` (sem *path traversal*). Quando `allow_overwrite=False`, gera sufixo incremental ou falha explicitamente caso já exista (evitando sobrescrita acidental).
  - Funções puras de geração em memória (`generate_asset_image(config) -> Image.Image`) e persistência (`generate_and_save_asset(config, assets_root, *, allow_overwrite=False) -> GeneratedAsset`).
- **Restrições arquiteturais:**
  - Nenhuma importação de `PySide6`, `PyQt*` ou `editor/`.
  - Apenas biblioteca padrão + `Pillow` (já presente no projeto) e imports internos permitidos de `core/`.

### 2.2 Camada `editor/` (`editor/asset_generator_dialog.py` e integração em `editor/app.py`)
- Novo diálogo `AssetGeneratorDialog(QDialog)`:
  - Controles:
    - **Tipo**: `Autotile 6 vizinhos` / `Tile fixo / Spritesheet vertical`
    - **Ambiente**: `Externo` / `Interno`
    - **Tema**: os 6 temas obrigatórios
    - **Nome do arquivo**: `QLineEdit`
    - **Tamanho do tile**: `tile_width` / `tile_height` (`QSpinBox`)
    - **Quantidade**: `cols` / `rows` (`QSpinBox`, habilitados para spritesheet vertical; informativos/padrão `8×8` para autotile)
    - **Seed**: `QSpinBox`
    - Botão **Pré-visualizar**: renderiza a imagem RGBA gerada em memória em um `QLabel`/área de preview com fundo xadrez de transparência.
    - Botão **Gerar e Salvar**: grava o PNG em `assets/tiles/` ou `assets/autotiles/`, exibe feedback de sucesso/erro e sinaliza/executa atualização do catálogo e da paleta.
- Integração em `EditorMainWindow` (`editor/app.py`):
  - Ação **"Gerar Asset..."** acessível na **toolbar** e no **menu** da janela principal.
  - Ao salvar um asset pelo diálogo, chama o fluxo de recarregamento do catálogo e `AssetPaletteWidget.refresh()` mantendo a ordenação alfabética.

## 3. Fora de Escopo
- Exportação JSON/PNG do mapa completo (escopo da mudança `015`).
- Uso de modelos de IA externos/rede ou geração baseada em nuvem.
- Alteração no formato de `schemas/map.schema.json` ou `schemas/project.schema.json`.
- Qualquer módulo de `runtime/`, `pygame-ce`, colisão ou eventos de jogo.

## 4. Arquivos Afetados (na etapa do Implementador)
- `core/asset_generator.py` *(novo)*
- `editor/asset_generator_dialog.py` *(novo)*
- `editor/app.py` *(edição pontual para ação na toolbar/menu e refresh do catálogo/paleta)*
- `tests/unit/test_asset_generator.py` *(novo)*
- `tests/ui/test_asset_generator_dialog.py` *(novo)*
