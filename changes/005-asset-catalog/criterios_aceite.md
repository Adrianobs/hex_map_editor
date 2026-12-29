# Critérios de Aceite — `005` Catálogo Global de Assets (`core/asset_catalog.py`)

1. **Fronteira arquitetural:**
   - `core/asset_catalog.py` não importa `PySide6`, `PyQt*` ou `editor`.
   - `scripts/check_architecture.py` e `scripts/verify_all.py` passam com código de saída `0`.

2. **Varredura global e distinção de tipo:**
   - Varre automaticamente `assets/autotiles/` (marcando `asset_kind="autotile"`) e `assets/tiles/` (marcando `asset_kind="tile"`).
   - Ambos ficam disponíveis no mesmo `AssetCatalog`, independentemente do mapa ativo.

3. **Ordenação determinística:**
   - Os arquivos de cada categoria são retornados em ordem alfabética pelo nome do arquivo, case-insensitive e estável (ex.: `a.png`, `B.png`, `c.png`).

4. **Leitura PNG RGBA real:**
   - Lê arquivos PNG preservando o canal alfa real (RGBA).
   - Identifica corretamente pixels opacos, semi-transparentes e 100% transparentes.

5. **Spritesheets de largura fixa e altura vertical infinita:**
   - Fatia imagens com largura fixa e qualquer quantidade de linhas (sem limite máximo artificial de altura, ex.: 10, 50 ou 100 linhas).
   - Mantém ordem de leitura **esquerda → direita, cima → baixo**.
   - Atribui `tile_index` sequencial (`0, 1, 2, ...`).
   - Com `skip_transparent=True`, células 100% transparentes não são incluídas nos recortes retornados (sem quebrar a ordem dos tiles visíveis).
   - Com `skip_transparent=False`, todas as células válidas da grade são incluídas.

6. **Compatibilidade com modelo de mapa e schema:**
   - `asset_kind` (`"autotile"` | `"tile"`), `asset_file` e `tile_index` são diretamente compatíveis com `PlacedTile` (`core/map_model.py`) e `schemas/map.schema.json`.

7. **Robustez e tratamento de erros:**
   - Pastas inexistentes ou vazias retornam catálogo vazio sem lançar exceção.
   - Arquivos não-PNG (ex.: `.txt`, `.jpg`, `.json`) são ignorados silenciosamente (ou listados apenas como ignorados, sem erro fatal).
   - PNGs corrompidos ou com dimensões menores que um tile são ignorados com aviso registrado em `warnings`, sem interromper a varredura dos demais arquivos.
