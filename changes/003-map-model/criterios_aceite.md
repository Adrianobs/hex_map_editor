# Critérios de Aceite — Mudança `003`: Modelo de Mapa e Persistência JSON

- [ ] **CA-01 (Pureza do `core/`):** `core/map_model.py` não importa `PySide6`, `PyQt*` ou `editor/`.
- [ ] **CA-02 (4 camadas padrão):** Todo novo mapa criado sem lista explícita de camadas nasce exatamente com as 4 camadas padrão na ordem:
  1. `ground` (`"Chão"`)
  2. `ground_decor` (`"Decoração de Chão"`)
  3. `objects` (`"Objetos"`)
  4. `overhead` (`"Alados / Aéreo"`)
  com `visible=True`, `opacity=1.0`, `locked=False` e `z_index` de `0` a `3`.
- [ ] **CA-03 (N camadas dinâmicas):** É possível adicionar novas camadas (com `id` único), remover camadas, renomear camadas e reordenar camadas livremente, mantendo `z_index` consistente.
- [ ] **CA-04 (Operações de tile e `locked`):** `get_tile`, `set_tile` e `remove_tile` operam por `(q, r)` na camada indicada. Tentativas de `set_tile` ou `remove_tile` em uma camada com `locked=True` são bloqueadas com exceção explícita.
- [ ] **CA-05 (Metadados de instância):** `PlacedTile` suporta `tileset_id`, `tile_id`, `autotile_mask`, `scale` (default `1.0`, faixa `0.25`–`4.0`), `offset_x` (`0.0`), `offset_y` (`0.0`), `anchor` (`"center"` ou `"bottom_center"`), `asset_kind` (`"autotile"` | `"tile"`), `asset_file` e `tile_index`.
- [ ] **CA-06 (Round-trip JSON e Schema):** `to_dict()` gera um dicionário 100% válido segundo `schemas/map.schema.json`. `from_dict()` reconstrói o mapa com fidelidade (incluindo chaves `(q, r)` a partir de `"q,r"`).
- [ ] **CA-07 (Persistência validada):** `save_map(hex_map, path)` valida o documento contra `schemas/map.schema.json` e grava o arquivo JSON; `load_map(path)` carrega e valida o arquivo, rejeitando documentos inválidos (ex.: `scale` fora da faixa, `orientation` inválida, campo extra proibido por `additionalProperties: false`).
- [ ] **CA-08 (Verificação automatizada):** `.venv\Scripts\python.exe scripts/verify_all.py` passa com código de saída `0`.
