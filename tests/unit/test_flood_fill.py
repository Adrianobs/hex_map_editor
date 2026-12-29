"""Testes unitários para core/flood_fill.py (Balde em Lote / Flood Fill)."""

from __future__ import annotations

import pytest

import core.flood_fill as flood_fill_module
from core.autotile import compute_autotile_mask, update_region_autotiles
from core.flood_fill import find_connected_region, flood_fill_layer
from core.hex_math import hex_neighbors
from core.history import UndoRedoStack
from core.map_model import HexMap, PlacedTile


def _autotile(asset_file: str) -> PlacedTile:
    return PlacedTile(
        tileset_id=asset_file,
        tile_id="0",
        asset_kind="autotile",
        asset_file=asset_file,
        tile_index=None,
    )


def _fixed_tile(asset_file: str, tile_index: int = 0) -> PlacedTile:
    return PlacedTile(
        tileset_id=asset_file,
        tile_id=str(tile_index),
        asset_kind="tile",
        asset_file=asset_file,
        tile_index=tile_index,
    )


def test_flood_fill_empty_map_fills_all_cells_and_records_single_undo() -> None:
    hex_map = HexMap.create_default(width=5, height=5)
    layer = hex_map.get_layer("ground")
    assert layer is not None
    history = UndoRedoStack(hex_map)

    result = flood_fill_layer(
        hex_map,
        layer,
        2,
        2,
        _autotile("grass.png"),
        history=history,
    )

    assert result.changed is True
    assert len(result.filled_coords) == 25
    assert len(layer.tiles) == 25
    assert history.undo_count == 1
    assert result.command is not None

    for r in range(5):
        for q in range(5):
            tile = layer.tiles[(q, r)]
            assert tile.asset_file == "grass.png"
            assert tile.autotile_mask == compute_autotile_mask(layer, q, r)


def test_flood_fill_enclosed_region_respects_border() -> None:
    hex_map = HexMap.create_default(width=5, height=5)
    layer = hex_map.get_layer("ground")
    assert layer is not None
    history = UndoRedoStack(hex_map)

    # Cerca o centro (2, 2) com seus 6 vizinhos diretos de pedra
    border_coords = set(hex_neighbors(2, 2))
    for coord in border_coords:
        layer.tiles[coord] = _autotile("stone.png")
    update_region_autotiles(layer, border_coords)

    result = flood_fill_layer(
        hex_map,
        layer,
        2,
        2,
        _autotile("water.png"),
        history=history,
    )

    assert set(result.filled_coords) == {(2, 2)}
    assert layer.tiles[(2, 2)].asset_file == "water.png"
    assert layer.tiles[(2, 2)].autotile_mask == 0
    for coord in border_coords:
        assert layer.tiles[coord].asset_file == "stone.png"
    # Células externas à cerca continuam vazias
    assert (0, 0) not in layer.tiles
    assert history.undo_count == 1


def test_flood_fill_replaces_autotile_region_and_updates_borders_in_single_batch(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    hex_map = HexMap.create_default(width=4, height=4)
    layer = hex_map.get_layer("ground")
    assert layer is not None
    history = UndoRedoStack(hex_map)

    # Preenche mapa inteiro com grama
    for r in range(4):
        for q in range(4):
            layer.tiles[(q, r)] = _autotile("grass.png")
    # Coloca barreira vertical de pedra em q=2
    for r in range(4):
        layer.tiles[(2, r)] = _autotile("stone.png")
    update_region_autotiles(layer, list(layer.tiles.keys()))

    call_count = 0
    original_fn = update_region_autotiles

    def _spy_update_region_autotiles(target_layer, coords):
        nonlocal call_count
        call_count += 1
        return original_fn(target_layer, coords)

    monkeypatch.setattr(
        flood_fill_module,
        "update_region_autotiles",
        _spy_update_region_autotiles,
    )

    # Substitui a região de grama à esquerda (q in {0, 1}) por água
    result = flood_fill_layer(
        hex_map,
        layer,
        0,
        0,
        _autotile("water.png"),
        history=history,
    )

    assert call_count == 1
    assert len(result.filled_coords) == 8
    assert history.undo_count == 1

    # Região à esquerda virou água; barreira e direita permaneceram intactas
    for r in range(4):
        for q in range(4):
            tile = layer.tiles[(q, r)]
            if q < 2:
                assert tile.asset_file == "water.png"
            elif q == 2:
                assert tile.asset_file == "stone.png"
            else:
                assert tile.asset_file == "grass.png"
            assert tile.autotile_mask == compute_autotile_mask(layer, q, r)


def test_flood_fill_undo_and_redo_restore_entire_region_and_masks() -> None:
    hex_map = HexMap.create_default(width=4, height=4)
    layer = hex_map.get_layer("ground")
    assert layer is not None
    history = UndoRedoStack(hex_map)

    # Borda de água em r=0
    for q in range(4):
        layer.tiles[(q, 0)] = _autotile("water.png")
    update_region_autotiles(layer, [(q, 0) for q in range(4)])

    snapshot_before = {
        coord: (tile.asset_file, tile.autotile_mask)
        for coord, tile in layer.tiles.items()
    }

    result = flood_fill_layer(
        hex_map,
        layer,
        1,
        1,
        _autotile("water.png"),
        history=history,
    )
    assert len(result.filled_coords) == 12
    assert history.undo_count == 1

    snapshot_after = {
        coord: (tile.asset_file, tile.autotile_mask)
        for coord, tile in layer.tiles.items()
    }

    # 1 único undo restaura tudo (inclusive máscaras da borda r=0)
    assert history.undo() is True
    assert history.undo_count == 0
    assert history.redo_count == 1
    restored_before = {
        coord: (tile.asset_file, tile.autotile_mask)
        for coord, tile in layer.tiles.items()
    }
    assert restored_before == snapshot_before

    # 1 único redo reaplica tudo
    assert history.redo() is True
    assert history.undo_count == 1
    assert history.redo_count == 0
    restored_after = {
        coord: (tile.asset_file, tile.autotile_mask)
        for coord, tile in layer.tiles.items()
    }
    assert restored_after == snapshot_after


def test_flood_fill_noop_same_tile_does_not_call_autotile_or_push_history(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    hex_map = HexMap.create_default(width=3, height=3)
    layer = hex_map.get_layer("ground")
    assert layer is not None
    history = UndoRedoStack(hex_map)

    layer.tiles[(1, 1)] = _autotile("grass.png")
    update_region_autotiles(layer, [(1, 1)])

    called = False

    def _fail_if_called(*_args, **_kwargs):
        nonlocal called
        called = True
        return {}

    monkeypatch.setattr(flood_fill_module, "update_region_autotiles", _fail_if_called)

    result = flood_fill_layer(
        hex_map,
        layer,
        1,
        1,
        _autotile("grass.png"),
        history=history,
    )

    assert result.changed is False
    assert result.filled_coords == ()
    assert result.command is None
    assert called is False
    assert history.undo_count == 0


def test_flood_fill_locked_layer_makes_no_changes() -> None:
    hex_map = HexMap.create_default(width=3, height=3)
    layer = hex_map.get_layer("ground")
    assert layer is not None
    layer.locked = True
    history = UndoRedoStack(hex_map)

    result = flood_fill_layer(
        hex_map,
        layer,
        1,
        1,
        _autotile("grass.png"),
        history=history,
    )

    assert result.changed is False
    assert layer.tiles == {}
    assert history.undo_count == 0


def test_flood_fill_out_of_bounds_is_noop() -> None:
    hex_map = HexMap.create_default(width=3, height=3)
    layer = hex_map.get_layer("ground")
    assert layer is not None
    history = UndoRedoStack(hex_map)

    for coord in [(-1, 0), (0, -1), (3, 0), (0, 3), (10, 10)]:
        result = flood_fill_layer(
            hex_map,
            layer,
            coord[0],
            coord[1],
            _autotile("grass.png"),
            history=history,
        )
        assert result.changed is False
        assert find_connected_region(hex_map, layer, coord[0], coord[1]) == []

    assert layer.tiles == {}
    assert history.undo_count == 0


def test_flood_fill_fixed_tiles_do_not_receive_autotile_mask() -> None:
    hex_map = HexMap.create_default(width=3, height=3)
    layer = hex_map.get_layer("ground")
    assert layer is not None
    history = UndoRedoStack(hex_map)

    result = flood_fill_layer(
        hex_map,
        layer,
        0,
        0,
        _fixed_tile("props.png", tile_index=2),
        history=history,
    )

    assert len(result.filled_coords) == 9
    assert history.undo_count == 1
    for tile in layer.tiles.values():
        assert tile.asset_kind == "tile"
        assert tile.tile_index == 2
        assert tile.autotile_mask is None

    # Substituir região de tiles fixos por autotile
    result2 = flood_fill_layer(
        hex_map,
        layer,
        1,
        1,
        _autotile("grass.png"),
        history=history,
    )
    assert len(result2.filled_coords) == 9
    assert history.undo_count == 2
    for coord, tile in layer.tiles.items():
        assert tile.asset_kind == "autotile"
        assert tile.autotile_mask == compute_autotile_mask(layer, *coord)


def test_flood_fill_large_area_iterative_without_recursion_error() -> None:
    hex_map = HexMap.create_default(width=60, height=60)
    layer = hex_map.get_layer("ground")
    assert layer is not None
    history = UndoRedoStack(hex_map)

    result = flood_fill_layer(
        hex_map,
        layer,
        0,
        0,
        _fixed_tile("ground.png", tile_index=0),
        history=history,
    )

    assert len(result.filled_coords) == 3600
    assert len(layer.tiles) == 3600
    assert history.undo_count == 1
