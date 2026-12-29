# Plano de Testes em Lote — Mudança `003`: Modelo de Mapa e Persistência JSON

## 1. Testes Unitários (`tests/unit/test_map_model.py`)
1. **Criação padrão e 4 camadas:**
   - Criar `HexMap()` / `HexMap.create(...)` e verificar as 4 camadas padrão (`ground`, `ground_decor`, `objects`, `overhead`), nomes em português, `visible=True`, `opacity=1.0`, `locked=False` e `z_index` `0..3`.
2. **Operações dinâmicas de camadas:**
   - Adicionar uma 5ª camada (ex.: `lighting`), verificar duplicidade de `id` rejeitada.
   - Renomear camada existente.
   - Reordenar camadas e verificar atualização de `z_index`.
   - Remover camada e verificar atualização de `z_index` e erro ao remover `id` inexistente.
3. **Manipulação de tiles e trava `locked`:**
   - Definir, obter e remover tile em `(q, r)` na mesma coordenada em camadas diferentes (`ground` e `objects` coexistindo).
   - Verificar que `set_tile` e `remove_tile` falham quando `layer.locked = True`.
4. **Metadados de instância (`PlacedTile`):**
   - Criar tile de chão com `asset_kind="autotile"`, `autotile_mask=42`, `anchor="center"`.
   - Criar objeto com `asset_kind="tile"`, `asset_file="props.png"`, `tile_index=7`, `scale=1.5`, `offset_x=4.0`, `offset_y=-8.0`, `anchor="bottom_center"`.
   - Validar rejeição de `scale` fora de `[0.25, 4.0]`, `opacity` fora de `[0.0, 1.0]` e `autotile_mask` fora de `[0, 63]`.
5. **Serialização `to_dict()` / `from_dict()`:**
   - Garantir que `to_dict()` valida sem erros contra `schemas/map.schema.json`.
   - Garantir que chaves `(q, r)` (incluindo negativas, ex.: `(-2, 5)`) são serializadas como `"-2,5"` e restauradas como `(-2, 5)`.
   - Garantir que `from_dict()` preserva todas as camadas, tiles e metadados.
6. **Persistência `save_map` / `load_map`:**
   - Usar `tmp_path` do `pytest` para salvar um mapa completo, recarregar e comparar equivalência.
   - Testar carregamento de JSON inválido (ex.: campo obrigatório ausente, `additionalProperties`, `scale=5.0`) esperando erro de validação.

## 2. Testes de UI (`tests/ui/`)
- Não há novos componentes de UI nesta mudança (escopo restrito a `core/map_model.py`).
- O smoke test existente (`python -m editor` / `pytest tests/ui/`) deve continuar passando sem regressão.

## 3. Verificação Final
- Executar `.venv\Scripts\python.exe scripts/verify_all.py` (inclui `check_architecture.py` e `pytest`).
