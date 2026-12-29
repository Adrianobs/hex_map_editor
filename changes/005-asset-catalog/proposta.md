# Proposta — `005` Catálogo Global de Assets e Spritesheets de Altura Infinita (`core/asset_catalog.py`)

## 1. Contexto e Objetivo
O `hex_map_editor` precisa de um catálogo global de assets em `core/asset_catalog.py` que descubra, ordene, valide e fatie automaticamente todas as imagens PNG RGBA presentes em:
- `assets/autotiles/` (`asset_kind = "autotile"`)
- `assets/tiles/` (`asset_kind = "tile"`)

Todos os assets descobertos ficam disponíveis automaticamente para todos os mapas do projeto, sem acoplar assets a um mapa específico.

## 2. Escopo da Mudança
### Incluído
- Novo módulo puro em `core/asset_catalog.py` (sem qualquer import de `PySide6`, `PyQt*` ou `editor/`).
- Adição de `Pillow>=10.0` em `requirements.txt` para leitura confiável de PNG RGBA com transparência real, inspeção de dimensões e fatiamento de spritesheets (evitando parser PNG manual frágil).
- Modelos de dados imutáveis/dataclasses em `core/asset_catalog.py`:
  - `AssetEntry`: representa um arquivo descoberto (`asset_kind`, `asset_file`, `path`, `width`, `height`, `columns`, `rows`, `tile_width`, `tile_height`, `tiles`).
  - `TileSlice`: representa um recorte individual (`asset_kind`, `asset_file`, `tile_index`, `column`, `row`, `x`, `y`, `width`, `height`, `is_transparent`, `rgba_bytes` opcional/sob demanda ou função helper de recorte).
  - `AssetCatalog`: resultado da varredura com listas ordenadas `autotiles`, `tiles`, índice de lookup e `warnings` (erros não fatais de arquivos ignorados/corrompidos).
- Varredura automática das pastas `assets/autotiles/` e `assets/tiles/` a partir de uma raiz configurável (`project_root` / `assets_root`).
- Ordenação determinística em **ordem alfabética** pelo nome do arquivo (`name.casefold()`, estável).
- Suporte a **spritesheets / tilesets estilo RPG Maker** com:
  - **Largura fixa** (ex.: `columns` × `tile_width` px, ou `tile_width`/`tile_height` configuráveis).
  - **Altura vertical infinita** (quantas linhas existirem para baixo, sem limite máximo de altura).
- Fatiamento preservando a ordem de leitura (**esquerda → direita, cima → baixo**), atribuindo `tile_index` sequencial (`0, 1, 2, ...`).
- Opção `skip_transparent: bool = True` para ignorar células 100% transparentes (`alpha == 0` em todos os pixels), preservando a consistência do `tile_index`.
- Distinção clara entre `asset_kind` (`"autotile"` vs `"tile"`), compatível com `PlacedTile` em `core/map_model.py` e `schemas/map.schema.json`.
- Tratamento limpo (sem crash) de:
  - pastas inexistentes ou vazias;
  - arquivos não-PNG (ignorados);
  - imagens corrompidas ou ilegíveis (registradas em `warnings` e ignoradas);
  - dimensões inválidas (ex.: largura menor que `tile_width`, altura menor que `tile_height`, ou não múltiplas quando aplicável).

### Fora de Escopo
- Interface gráfica / paleta em abas na barra lateral (`011`).
- Cálculo de bitmask de 6 vizinhos (`006`).
- Renderização no canvas (`007`).
- Geração procedural de assets (`014`).

## 3. Fronteira Arquitetural
- `core/asset_catalog.py` importa apenas biblioteca padrão Python e `Pillow` (`PIL.Image`).
- Proibido importar `PySide6`, `PyQt*` ou `editor`.
- Compatível com `scripts/check_architecture.py`.
- Reutiliza os contratos de `asset_kind` (`"autotile"` | `"tile"`), `asset_file` e `tile_index` já presentes em `core/map_model.py` e `schemas/map.schema.json`.

## 4. Riscos e Mitigações
- **Dependência externa (`Pillow`):** adicionar `Pillow>=10.0` em `requirements.txt` e instalar no `.venv` na etapa de implementação.
- **Memória em spritesheets muito altos:** não é necessário carregar todos os recortes RGBA em memória de uma só vez; metadados (`TileSlice`) podem ser armazenados de forma leve e os bytes RGBA extraídos sob demanda quando solicitados pelo editor/teste.
