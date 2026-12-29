# Proposta — Mudança `003`: Modelo de Mapa, 4 Camadas Padrão (N dinâmicas) e Persistência JSON

## 1. Objetivo
Implementar `core/map_model.py` em Python puro (sem `PySide6`, `PyQt*` ou `editor/`), fornecendo o modelo de dados completo de um mapa hexagonal alinhado exatamente com `schemas/map.schema.json`, incluindo:

- Criação de novos mapas com **4 camadas semânticas padrão** (suportando adicionar, remover, renomear e reordenar N camadas livremente).
- Operações de leitura, escrita e remoção de tiles/objetos por coordenada `(q, r)` em cada camada, respeitando `locked`.
- Suporte a metadados de instância (`asset_kind`, `asset_file`, `tile_index`, `scale`, `offset_x`, `offset_y`, `anchor`, `autotile_mask`).
- Serialização `to_dict()` / `from_dict()` e persistência `save_map(path)` / `load_map(path)` validadas contra `schemas/map.schema.json`.

## 2. Escopo e Fronteiras Arquiteturais
- **Dentro do escopo:**
  - `core/map_model.py`: dataclasses/modelos puros (`PlacedTile`, `MapLayer`, `HexMap`), constantes de camadas padrão e funções de persistência/validação JSON Schema.
  - `tests/unit/test_map_model.py`: testes unitários cobrindo criação, camadas dinâmicas, manipulação de tiles, `locked`, serialização, persistência e validação de schema.
- **Fora do escopo:**
  - Alterações em `editor/` (canvas, painel de camadas, diálogo salvar/abrir).
  - Alterações em `schemas/map.schema.json` (o modelo deve se alinhar ao schema existente).
  - Recálculo de autotile (será tratado em `006`) ou `UndoRedoStack` (será tratado em `008`).
  - Qualquer import de `PySide6`, `PyQt*` ou `editor` dentro de `core/`.

## 3. Design de Dados (`core/map_model.py`)

### 3.1 Constantes
- `SCHEMA_VERSION = "1.0.0"` (compatível com `^[0-9]+\.[0-9]+\.[0-9]+$`).
- `DEFAULT_LAYERS`:
  1. `id="ground"`, `name="Chão"`, `z_index=0`, `anchor_default="center"`
  2. `id="ground_decor"`, `name="Decoração de Chão"`, `z_index=1`, `anchor_default="center"`
  3. `id="objects"`, `name="Objetos"`, `z_index=2`, `anchor_default="bottom_center"`
  4. `id="overhead"`, `name="Alados / Aéreo"`, `z_index=3`, `anchor_default="center"`

### 3.2 `PlacedTile`
Alinhado com `#/$defs/placed_tile` de `schemas/map.schema.json`:
- Obrigatórios: `tileset_id: str`, `tile_id: str`
- Opcionais:
  - `autotile_mask: int | None = None` (`0..63`)
  - `scale: float = 1.0` (`0.25..4.0`)
  - `offset_x: float = 0.0`
  - `offset_y: float = 0.0`
  - `anchor: Literal["center", "bottom_center"] = "center"` (default `"bottom_center"` quando criado para a camada `objects`)
  - `asset_kind: Literal["autotile", "tile"] | None = None`
  - `asset_file: str | None = None`
  - `tile_index: int | None = None` (`>= 0`)

### 3.3 `MapLayer`
Alinhado com `#/$defs/layer` de `schemas/map.schema.json`:
- `id: str`
- `name: str`
- `visible: bool = True`
- `opacity: float = 1.0` (`0.0..1.0`)
- `locked: bool = False`
- `z_index: int = 0`
- `tiles: dict[tuple[int, int], PlacedTile] = field(default_factory=dict)`

Na serialização JSON, as chaves `(q, r)` são convertidas para `"q,r"` e reconstruídas para `(int(q), int(r))` em `from_dict()`.

### 3.4 `HexMap`
Alinhado com o documento raiz de `schemas/map.schema.json`:
- `schema_version: str = "1.0.0"`
- `name: str = "Novo Mapa"`
- `width: int = 16`
- `height: int = 16`
- `hex_size: float = 32.0`
- `iso_y_scale: float = 0.7`
- `orientation: Literal["pointy_top", "flat_top"] = "pointy_top"`
- `layers: list[MapLayer]` (iniciada com as 4 camadas padrão via `HexMap.create(...)` ou `default_factory`)
- `tilesets: list[dict[str, Any]] = field(default_factory=list)`

### 3.5 Operações Essenciais
- **Camadas:**
  - `get_layer(layer_id) -> MapLayer | None`
  - `add_layer(layer_id, name, *, visible=True, opacity=1.0, locked=False, index=None) -> MapLayer` (rejeita `id` duplicado e atualiza `z_index` sequencialmente)
  - `remove_layer(layer_id) -> MapLayer` (rejeita `id` inexistente e reindexa `z_index`)
  - `rename_layer(layer_id, new_name) -> MapLayer`
  - `reorder_layers(layer_ids: Sequence[str]) -> None` (ou `move_layer(layer_id, new_index)`) atualizando `z_index`
- **Tiles em `(q, r)`:**
  - `get_tile(layer_id, q, r) -> PlacedTile | None`
  - `set_tile(layer_id, q, r, tile: PlacedTile) -> None` (respeita `locked` levantando `PermissionError` ou `ValueError` consistente; documentar exceção clara — ex.: `ValueError` ou `PermissionError`)
  - `remove_tile(layer_id, q, r) -> PlacedTile | None` (respeita `locked`)
- **Serialização e Persistência:**
  - `to_dict() -> dict[str, Any]` (omite campos opcionais `None` para manter conformidade estrita com `additionalProperties: false` e tipos do schema)
  - `from_dict(data: dict[str, Any]) -> HexMap` (valida contra `schemas/map.schema.json` antes de instanciar)
  - `validate_map_dict(data: dict[str, Any]) -> None` (usa `jsonschema` com `schemas/map.schema.json`)
  - `save_map(hex_map: HexMap, path: str | Path) -> Path` (valida e grava UTF-8 com `indent=2`)
  - `load_map(path: str | Path) -> HexMap` (lê UTF-8, valida contra o schema e retorna `HexMap`)
