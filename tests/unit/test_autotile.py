"""Testes unitários para o módulo puro de autotiles hexagonais (`core/autotile.py`)."""

from __future__ import annotations

import pytest

from core.autotile import (
    AUTOTILE_DIRECTION_BITS,
    BIT_EAST,
    BIT_NORTHEAST,
    BIT_NORTHWEST,
    BIT_SOUTHEAST,
    BIT_SOUTHWEST,
    BIT_WEST,
    MAX_AUTOTILE_MASK,
    compute_autotile_mask,
    is_autotile,
    tiles_connect,
    update_cell_and_neighbors,
    update_region_and_borders,
)
from core.hex_math import HEX_DIRECTIONS, hex_distance, hex_neighbors
from core.map_model import HexMap, MapLayer, PlacedTile, validate_map_dict


def _make_autotile(
    asset_file: str = "grass_autotile.png",
    *,
    mask: int | None = None,
) -> PlacedTile:
    return PlacedTile(
        tileset_id="terrain",
        tile_id="grass",
        autotile_mask=mask,
        asset_kind="autotile",
        asset_file=asset_file,
    )


def _make_fixed_tile(asset_file: str = "rock.png") -> PlacedTile:
    return PlacedTile(
        tileset_id="props",
        tile_id="rock",
        asset_kind="tile",
        asset_file=asset_file,
    )


def test_direction_bits_match_hex_directions() -> None:
    assert AUTOTILE_DIRECTION_BITS == (
        BIT_EAST,
        BIT_NORTHEAST,
        BIT_NORTHWEST,
        BIT_WEST,
        BIT_SOUTHWEST,
        BIT_SOUTHEAST,
    )
    assert AUTOTILE_DIRECTION_BITS == (1, 2, 4, 8, 16, 32)
    assert sum(AUTOTILE_DIRECTION_BITS) == MAX_AUTOTILE_MASK == 63


def test_isolated_autotile_has_mask_zero() -> None:
    layer = MapLayer(id="ground", name="Chão")
    layer.tiles[(0, 0)] = _make_autotile()

    assert compute_autotile_mask(layer, 0, 0) == 0


@pytest.mark.parametrize("direction_idx", range(6))
def test_each_individual_neighbor_sets_exact_bit(direction_idx: int) -> None:
    layer = MapLayer(id="ground", name="Chão")
    dq, dr = HEX_DIRECTIONS[direction_idx]
    layer.tiles[(0, 0)] = _make_autotile()
    layer.tiles[(dq, dr)] = _make_autotile()

    expected_bit = 1 << direction_idx
    assert compute_autotile_mask(layer, 0, 0) == expected_bit


def test_surrounded_autotile_has_mask_63() -> None:
    layer = MapLayer(id="ground", name="Chão")
    layer.tiles[(2, -1)] = _make_autotile()
    for nq, nr in hex_neighbors(2, -1):
        layer.tiles[(nq, nr)] = _make_autotile()

    assert compute_autotile_mask(layer, 2, -1) == 63


def test_connection_rules_ignore_different_assets_fixed_tiles_and_empty() -> None:
    layer = MapLayer(id="ground", name="Chão")
    center = _make_autotile("grass_autotile.png")
    layer.tiles[(0, 0)] = center

    neighbors = hex_neighbors(0, 0)
    # 0: outro autotile (asset_file diferente)
    layer.tiles[neighbors[0]] = _make_autotile("water_autotile.png")
    # 1: tile fixo
    layer.tiles[neighbors[1]] = _make_fixed_tile("grass_autotile.png")
    # 2: tile sem asset_kind
    layer.tiles[neighbors[2]] = PlacedTile(
        tileset_id="legacy",
        tile_id="plain",
        asset_kind=None,
        asset_file="grass_autotile.png",
    )
    # 3: autotile sem asset_file
    layer.tiles[neighbors[3]] = PlacedTile(
        tileset_id="terrain",
        tile_id="broken",
        asset_kind="autotile",
        asset_file=None,
    )
    # 4 e 5: vazios

    assert is_autotile(center) is True
    assert is_autotile(layer.tiles[neighbors[1]]) is False
    assert is_autotile(layer.tiles[neighbors[2]]) is False
    assert is_autotile(layer.tiles[neighbors[3]]) is False
    assert is_autotile(None) is False

    assert tiles_connect(center, layer.tiles[neighbors[0]]) is False
    assert tiles_connect(center, layer.tiles[neighbors[1]]) is False
    assert compute_autotile_mask(layer, 0, 0) == 0


def test_compute_mask_returns_none_for_non_autotile_cells() -> None:
    layer = MapLayer(id="ground", name="Chão")
    layer.tiles[(1, 0)] = _make_fixed_tile()
    layer.tiles[(2, 0)] = PlacedTile(
        tileset_id="terrain",
        tile_id="no_file",
        asset_kind="autotile",
        asset_file=None,
    )

    assert compute_autotile_mask(layer, 0, 0) is None
    assert compute_autotile_mask(layer, 1, 0) is None
    assert compute_autotile_mask(layer, 2, 0) is None


def test_update_cell_and_neighbors_on_insert_and_erase_leaves_distant_untouched() -> None:
    layer = MapLayer(id="ground", name="Chão")
    layer.tiles[(0, 0)] = _make_autotile(mask=0)
    layer.tiles[(1, 0)] = _make_autotile(mask=0)
    # Tile fixo adjacente não deve ser alterado
    fixed = _make_fixed_tile()
    layer.tiles[(0, -1)] = fixed
    # Célula distante (distância 2) com máscara artificialmente desatualizada
    distant = _make_autotile(mask=42)
    layer.tiles[(2, 0)] = distant
    assert hex_distance((0, 0), (2, 0)) == 2

    updated_insert = update_cell_and_neighbors(layer, 0, 0)
    assert updated_insert == {
        (0, 0): BIT_EAST,
        (1, 0): BIT_WEST | BIT_EAST,
    }
    assert layer.tiles[(0, 0)].autotile_mask == BIT_EAST
    assert layer.tiles[(1, 0)].autotile_mask == (BIT_WEST | BIT_EAST)
    assert fixed.autotile_mask is None
    assert distant.autotile_mask == 42

    # Simulando borracha em (0, 0)
    del layer.tiles[(0, 0)]
    updated_erase = update_cell_and_neighbors(layer, 0, 0)
    assert updated_erase == {(1, 0): BIT_EAST}
    assert layer.tiles[(1, 0)].autotile_mask == BIT_EAST
    assert distant.autotile_mask == 42


def test_update_region_and_borders_updates_batch_and_borders_once() -> None:
    layer = MapLayer(id="ground", name="Chão")
    region = [(q, r) for q in range(3) for r in range(3)]
    for coord in region:
        layer.tiles[coord] = _make_autotile(mask=0)

    # Borda adjacente à região (distância 1 de (0, 0))
    border_coord = (-1, 0)
    layer.tiles[border_coord] = _make_autotile(mask=0)

    # Célula fora da região e da borda (distância >= 2 de toda a região)
    far_coord = (-3, 0)
    layer.tiles[far_coord] = _make_autotile(mask=55)

    # Passa coordenadas duplicadas propositalmente
    updated = update_region_and_borders(layer, region + [(0, 0), (1, 1)])

    assert border_coord in updated
    assert far_coord not in updated
    assert layer.tiles[far_coord].autotile_mask == 55

    for coord in [*region, border_coord]:
        assert layer.tiles[coord].autotile_mask == compute_autotile_mask(
            layer, coord[0], coord[1]
        )

    # Segunda chamada sem mudanças não altera nada
    assert update_region_and_borders(layer, region) == {}


def test_update_region_and_borders_empty_iterable_returns_empty_dict() -> None:
    layer = MapLayer(id="ground", name="Chão")
    layer.tiles[(0, 0)] = _make_autotile(mask=0)

    assert update_region_and_borders(layer, []) == {}
    assert layer.tiles[(0, 0)].autotile_mask == 0


def test_locked_layer_allows_read_but_blocks_updates() -> None:
    layer = MapLayer(id="ground", name="Chão", locked=True)
    layer.tiles[(0, 0)] = _make_autotile(mask=0)
    layer.tiles[(1, 0)] = _make_autotile(mask=0)

    # Somente leitura continua funcionando
    assert compute_autotile_mask(layer, 0, 0) == BIT_EAST

    with pytest.raises(PermissionError):
        update_cell_and_neighbors(layer, 0, 0)

    with pytest.raises(PermissionError):
        update_region_and_borders(layer, [(0, 0), (1, 0)])

    # Nenhuma mutação ocorreu
    assert layer.tiles[(0, 0)].autotile_mask == 0
    assert layer.tiles[(1, 0)].autotile_mask == 0


def test_updated_autotiles_pass_map_json_schema_validation() -> None:
    hex_map = HexMap.create_default(name="Mapa Autotile")
    ground = hex_map.get_layer("ground")
    assert ground is not None

    coords = [(0, 0), *hex_neighbors(0, 0)]
    for q, r in coords:
        hex_map.set_tile("ground", q, r, _make_autotile())

    update_region_and_borders(ground, coords)

    assert ground.tiles[(0, 0)].autotile_mask == 63
    for coord in coords:
        mask = ground.tiles[coord].autotile_mask
        assert mask is not None and 0 <= mask <= 63

    data = hex_map.to_dict()
    validate_map_dict(data)
