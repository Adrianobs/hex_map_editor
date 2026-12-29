"""Cálculo e atualização de bitmasks de autotiles hexagonais de 6 vizinhos.

Módulo puro de domínio (sem dependências de GUI) que reutiliza a ordem
determinística de ``HEX_DIRECTIONS`` e ``hex_neighbors`` de ``core.hex_math``
para calcular e atualizar ``autotile_mask`` (``0..63``) em camadas de mapa.
"""

from __future__ import annotations

from collections.abc import Iterable

from core.hex_math import AxialCoord, hex_neighbors
from core.map_model import MapLayer, PlacedTile

# Bits 0..5 alinhados exatamente à ordem de HEX_DIRECTIONS em core/hex_math.py:
# 0: Leste (1, 0), 1: Nordeste (1, -1), 2: Noroeste (0, -1),
# 3: Oeste (-1, 0), 4: Sudoeste (-1, 1), 5: Sudeste (0, 1).
BIT_EAST: int = 1 << 0
BIT_NORTHEAST: int = 1 << 1
BIT_NORTHWEST: int = 1 << 2
BIT_WEST: int = 1 << 3
BIT_SOUTHWEST: int = 1 << 4
BIT_SOUTHEAST: int = 1 << 5

AUTOTILE_DIRECTION_BITS: tuple[int, ...] = (
    BIT_EAST,
    BIT_NORTHEAST,
    BIT_NORTHWEST,
    BIT_WEST,
    BIT_SOUTHWEST,
    BIT_SOUTHEAST,
)
MAX_AUTOTILE_MASK: int = 63


def is_autotile(tile: PlacedTile | None) -> bool:
    """Retorna ``True`` quando ``tile`` representa um autotile válido."""
    return (
        tile is not None
        and tile.asset_kind == "autotile"
        and isinstance(tile.asset_file, str)
        and bool(tile.asset_file)
    )


def tiles_connect(a: PlacedTile | None, b: PlacedTile | None) -> bool:
    """Retorna ``True`` quando dois tiles são autotiles do mesmo ``asset_file``."""
    if not is_autotile(a) or not is_autotile(b):
        return False
    assert a is not None and b is not None
    return a.asset_file == b.asset_file


def compute_autotile_mask(layer: MapLayer, q: int, r: int) -> int | None:
    """Calcula o bitmask de 6 vizinhos (``0..63``) para a célula ``(q, r)``.

    Retorna ``None`` se a célula estiver vazia ou não contiver um autotile.
    Operação somente leitura: funciona mesmo em camadas com ``locked=True``.
    """
    tile = layer.tiles.get((q, r))
    if not is_autotile(tile):
        return None

    mask = 0
    for bit, neighbor_coord in zip(
        AUTOTILE_DIRECTION_BITS,
        hex_neighbors(q, r),
        strict=True,
    ):
        if tiles_connect(tile, layer.tiles.get(neighbor_coord)):
            mask |= bit
    return mask


def _require_unlocked(layer: MapLayer) -> None:
    if layer.locked:
        raise PermissionError(f"A camada {layer.id!r} está bloqueada (locked).")


def _apply_masks(
    layer: MapLayer,
    candidates: Iterable[AxialCoord],
) -> dict[AxialCoord, int]:
    updated: dict[AxialCoord, int] = {}
    for coord in candidates:
        tile = layer.tiles.get(coord)
        if not is_autotile(tile):
            continue
        assert tile is not None
        new_mask = compute_autotile_mask(layer, coord[0], coord[1])
        assert new_mask is not None
        if tile.autotile_mask != new_mask:
            tile.autotile_mask = new_mask
            updated[coord] = new_mask
    return updated


def update_cell_and_neighbors(
    layer: MapLayer,
    q: int,
    r: int,
) -> dict[AxialCoord, int]:
    """Recalcula ``autotile_mask`` apenas de ``(q, r)`` e seus 6 vizinhos diretos.

    Respeita ``layer.locked`` (levanta ``PermissionError`` sem mutar a camada)
    e retorna um dicionário apenas com as coordenadas cujo ``autotile_mask``
    efetivamente mudou.
    """
    _require_unlocked(layer)
    candidates = ((q, r), *hex_neighbors(q, r))
    return _apply_masks(layer, candidates)


def update_region_and_borders(
    layer: MapLayer,
    coords: Iterable[AxialCoord],
) -> dict[AxialCoord, int]:
    """Recalcula em lote ``coords`` e seus vizinhos imediatos sem duplicação.

    Cada célula afetada é recalculada no máximo uma vez, sem varrer o restante
    da camada. Respeita ``layer.locked`` (levanta ``PermissionError``).
    """
    _require_unlocked(layer)
    affected: set[AxialCoord] = set()
    for q, r in coords:
        affected.add((q, r))
        affected.update(hex_neighbors(q, r))
    if not affected:
        return {}
    return _apply_masks(layer, affected)


update_local_autotiles = update_cell_and_neighbors
update_region_autotiles = update_region_and_borders

__all__ = [
    "AUTOTILE_DIRECTION_BITS",
    "BIT_EAST",
    "BIT_NORTHEAST",
    "BIT_NORTHWEST",
    "BIT_SOUTHEAST",
    "BIT_SOUTHWEST",
    "BIT_WEST",
    "MAX_AUTOTILE_MASK",
    "compute_autotile_mask",
    "is_autotile",
    "tiles_connect",
    "update_cell_and_neighbors",
    "update_local_autotiles",
    "update_region_and_borders",
    "update_region_autotiles",
]
