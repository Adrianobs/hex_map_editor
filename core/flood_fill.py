"""Preenchimento em lote (Flood Fill) para camadas de mapas hexagonais.

Módulo puro de domínio (sem dependências de GUI) que executa busca em largura
iterativa (BFS com ``collections.deque``) usando os 6 vizinhos diretos de
``core.hex_math.hex_neighbors``, atualiza toda a região conectada em lote,
recalcula ``autotile_mask`` uma única vez via ``update_region_autotiles`` e
consolida a operação em uma única entrada no ``UndoRedoStack``.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, replace

from core.autotile import is_autotile, update_region_autotiles
from core.hex_math import AxialCoord, hex_neighbors
from core.history import LayerTilesCommand, TileChange, UndoRedoStack
from core.map_model import HexMap, MapLayer, PlacedTile


@dataclass(frozen=True)
class FloodFillResult:
    """Resultado estruturado de uma operação de preenchimento em lote."""

    filled_coords: tuple[AxialCoord, ...]
    updated_masks: dict[AxialCoord, int]
    command: LayerTilesCommand | None

    @property
    def changed(self) -> bool:
        """Retorna ``True`` quando ao menos uma célula foi modificada."""
        return bool(self.filled_coords)


def _in_bounds(hex_map: HexMap, q: int, r: int) -> bool:
    return 0 <= q < hex_map.width and 0 <= r < hex_map.height


def tiles_match(a: PlacedTile | None, b: PlacedTile | None) -> bool:
    """Retorna ``True`` quando duas células são equivalentes para Flood Fill.

    - Duas células vazias (``None`` e ``None``) correspondem entre si.
    - Para tiles preenchidos, compara ``(asset_kind, asset_file, tile_index)``
      (ignorando ``autotile_mask`` para não fragmentar terrenos contínuos).
    - Caso ``asset_kind`` não esteja definido em ambos, compara
      ``(tileset_id, tile_id)``.
    """
    if a is None and b is None:
        return True
    if a is None or b is None:
        return False
    if a.asset_kind is not None or b.asset_kind is not None:
        return (
            a.asset_kind == b.asset_kind
            and a.asset_file == b.asset_file
            and a.tile_index == b.tile_index
        )
    return a.tileset_id == b.tileset_id and a.tile_id == b.tile_id


def find_connected_region(
    hex_map: HexMap,
    layer: MapLayer,
    start_q: int,
    start_r: int,
) -> list[AxialCoord]:
    """Encontra iterativamente (BFS) a região conectada a partir de ``(start_q, start_r)``.

    Usa exclusivamente os 6 vizinhos diretos de ``core.hex_math.hex_neighbors``
    dentro dos limites ``0 <= q < hex_map.width`` e ``0 <= r < hex_map.height``.
    """
    if not _in_bounds(hex_map, start_q, start_r):
        return []

    origin_tile = layer.tiles.get((start_q, start_r))
    start_coord: AxialCoord = (int(start_q), int(start_r))
    visited: set[AxialCoord] = {start_coord}
    queue: deque[AxialCoord] = deque([start_coord])
    region: list[AxialCoord] = []

    while queue:
        q, r = queue.popleft()
        region.append((q, r))
        for nq, nr in hex_neighbors(q, r):
            if not _in_bounds(hex_map, nq, nr):
                continue
            neighbor_coord: AxialCoord = (nq, nr)
            if neighbor_coord in visited:
                continue
            if tiles_match(layer.tiles.get(neighbor_coord), origin_tile):
                visited.add(neighbor_coord)
                queue.append(neighbor_coord)

    return region


def flood_fill_layer(
    hex_map: HexMap,
    layer: MapLayer,
    start_q: int,
    start_r: int,
    replacement_tile: PlacedTile | None,
    history: UndoRedoStack | None = None,
    *,
    label: str = "Balde (Flood Fill)",
) -> FloodFillResult:
    """Preenche em lote a região conectada a partir de ``(start_q, start_r)``.

    Fluxo em lote:
    1. Valida ``layer.locked``, limites do mapa e condição de *no-op*.
    2. Coleta a região conectada via BFS iterativo (``find_connected_region``).
    3. Aplica ``replacement_tile`` em todas as células da região antes de
       recalcular máscaras.
    4. Executa ``update_region_autotiles(layer, region)`` **uma única vez**.
    5. Registra toda a operação como **1 única entrada** no ``UndoRedoStack``
       (quando ``history`` é fornecido).
    """
    if layer.locked or not _in_bounds(hex_map, start_q, start_r):
        return FloodFillResult(filled_coords=(), updated_masks={}, command=None)

    origin_tile = layer.tiles.get((start_q, start_r))
    if tiles_match(origin_tile, replacement_tile):
        return FloodFillResult(filled_coords=(), updated_masks={}, command=None)

    region = find_connected_region(hex_map, layer, start_q, start_r)
    if not region:
        return FloodFillResult(filled_coords=(), updated_masks={}, command=None)

    before_tiles: dict[AxialCoord, PlacedTile | None] = {}
    for coord in region:
        existing = layer.tiles.get(coord)
        before_tiles[coord] = replace(existing) if existing is not None else None
        if replacement_tile is None:
            layer.tiles.pop(coord, None)
        else:
            new_tile = replace(replacement_tile)
            if not is_autotile(new_tile):
                new_tile.autotile_mask = None
            layer.tiles[coord] = new_tile

    updated_masks = update_region_autotiles(layer, region)

    changes: dict[AxialCoord, TileChange] = {
        coord: TileChange(before=before_tiles[coord], after=layer.tiles.get(coord))
        for coord in region
    }
    command = LayerTilesCommand(layer_id=layer.id, changes=changes, label=label)

    if history is not None:
        history.push(command, execute=False, target=hex_map)

    return FloodFillResult(
        filled_coords=tuple(region),
        updated_masks=updated_masks,
        command=command,
    )


__all__ = [
    "FloodFillResult",
    "find_connected_region",
    "flood_fill_layer",
    "tiles_match",
]
