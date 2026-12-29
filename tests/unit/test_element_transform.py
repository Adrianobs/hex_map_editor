"""Testes unitários para transformação individual de elementos (scale e offset)."""

from __future__ import annotations

import math

import pytest

from core.history import UndoRedoStack
from core.map_model import HexMap, PlacedTile, validate_map_dict
from core.transform import (
    apply_tile_transform,
    reset_tile_transform,
    validate_transform,
)


def _sample_object_tile() -> PlacedTile:
    return PlacedTile(
        tileset_id="props",
        tile_id="pine_tree",
        asset_kind="tile",
        asset_file="trees.png",
        tile_index=3,
        anchor="bottom_center",
        scale=1.0,
        offset_x=0.0,
        offset_y=0.0,
    )


def test_apply_transform_updates_metadata_and_preserves_other_fields() -> None:
    hex_map = HexMap.create_default()
    layer = hex_map.get_layer("objects")
    assert layer is not None
    coord = (2, 3)
    layer.tiles[coord] = _sample_object_tile()

    cmd = apply_tile_transform(
        layer,
        coord,
        scale=1.5,
        offset_x=12.5,
        offset_y=-8.0,
    )

    assert cmd is not None
    updated = layer.tiles[coord]
    assert updated.scale == pytest.approx(1.5)
    assert updated.offset_x == pytest.approx(12.5)
    assert updated.offset_y == pytest.approx(-8.0)
    assert updated.tileset_id == "props"
    assert updated.tile_id == "pine_tree"
    assert updated.asset_kind == "tile"
    assert updated.asset_file == "trees.png"
    assert updated.tile_index == 3
    assert updated.anchor == "bottom_center"


@pytest.mark.parametrize("bad_scale", [0.1, 0.24, 4.01, 5.0, math.nan, math.inf])
def test_validate_transform_rejects_out_of_schema_scale(bad_scale: float) -> None:
    with pytest.raises(ValueError):
        validate_transform(bad_scale, 0.0, 0.0)


@pytest.mark.parametrize("edge_scale", [0.25, 4.0])
def test_validate_transform_accepts_schema_bounds(edge_scale: float) -> None:
    scale, ox, oy = validate_transform(edge_scale, -15.5, 22.0)
    assert scale == pytest.approx(edge_scale)
    assert ox == pytest.approx(-15.5)
    assert oy == pytest.approx(22.0)


def test_reset_tile_transform_and_noop_when_already_default() -> None:
    hex_map = HexMap.create_default()
    layer = hex_map.get_layer("objects")
    assert layer is not None
    history = UndoRedoStack(hex_map)
    coord = (1, 1)
    layer.tiles[coord] = PlacedTile(
        tileset_id="props",
        tile_id="rock",
        anchor="bottom_center",
        scale=2.0,
        offset_x=15.0,
        offset_y=-10.0,
    )

    cmd = reset_tile_transform(layer, coord, history=history)
    assert cmd is not None
    assert history.undo_count == 1
    assert layer.tiles[coord].scale == pytest.approx(1.0)
    assert layer.tiles[coord].offset_x == pytest.approx(0.0)
    assert layer.tiles[coord].offset_y == pytest.approx(0.0)

    noop_cmd = reset_tile_transform(layer, coord, history=history)
    assert noop_cmd is None
    assert history.undo_count == 1


def test_transactional_updates_consolidate_into_single_undo_redo_entry() -> None:
    hex_map = HexMap.create_default()
    layer = hex_map.get_layer("objects")
    assert layer is not None
    history = UndoRedoStack(hex_map)
    coord = (4, 2)
    layer.tiles[coord] = _sample_object_tile()

    history.begin_transaction("Transformar elemento", layer=layer)
    apply_tile_transform(layer, coord, scale=1.2, offset_x=2.0, offset_y=-1.0, history=history)
    apply_tile_transform(layer, coord, scale=1.6, offset_x=6.0, offset_y=-4.0, history=history)
    apply_tile_transform(layer, coord, scale=2.1, offset_x=10.0, offset_y=-7.5, history=history)
    committed = history.commit_transaction()

    assert committed is not None
    assert history.undo_count == 1
    assert layer.tiles[coord].scale == pytest.approx(2.1)
    assert layer.tiles[coord].offset_x == pytest.approx(10.0)
    assert layer.tiles[coord].offset_y == pytest.approx(-7.5)

    assert history.undo() is True
    assert layer.tiles[coord].scale == pytest.approx(1.0)
    assert layer.tiles[coord].offset_x == pytest.approx(0.0)
    assert layer.tiles[coord].offset_y == pytest.approx(0.0)

    assert history.redo() is True
    assert layer.tiles[coord].scale == pytest.approx(2.1)
    assert layer.tiles[coord].offset_x == pytest.approx(10.0)
    assert layer.tiles[coord].offset_y == pytest.approx(-7.5)


def test_locked_layer_empty_coord_and_identical_transform() -> None:
    hex_map = HexMap.create_default()
    layer = hex_map.get_layer("objects")
    assert layer is not None
    history = UndoRedoStack(hex_map)
    coord = (0, 0)
    layer.tiles[coord] = _sample_object_tile()

    # No-op em coordenada vazia
    assert (
        apply_tile_transform(
            layer, (9, 9), scale=1.5, offset_x=4.0, offset_y=4.0, history=history
        )
        is None
    )
    assert history.undo_count == 0

    # No-op com valores idênticos
    assert (
        apply_tile_transform(
            layer, coord, scale=1.0, offset_x=0.0, offset_y=0.0, history=history
        )
        is None
    )
    assert history.undo_count == 0

    # Bloqueio em camada travada
    layer.locked = True
    with pytest.raises(PermissionError):
        apply_tile_transform(
            layer, coord, scale=1.8, offset_x=5.0, offset_y=-3.0, history=history
        )
    assert layer.tiles[coord].scale == pytest.approx(1.0)
    assert history.undo_count == 0


def test_transformed_map_remains_valid_against_schema() -> None:
    hex_map = HexMap.create_default()
    layer = hex_map.get_layer("objects")
    assert layer is not None
    coord = (2, 2)
    layer.tiles[coord] = _sample_object_tile()
    apply_tile_transform(layer, coord, scale=1.75, offset_x=8.5, offset_y=-12.0)

    payload = hex_map.to_dict()
    validate_map_dict(payload)
    reloaded = HexMap.from_dict(payload)
    reloaded_layer = reloaded.get_layer("objects")
    assert reloaded_layer is not None
    assert reloaded_layer.tiles[coord].scale == pytest.approx(1.75)
    assert reloaded_layer.tiles[coord].offset_x == pytest.approx(8.5)
    assert reloaded_layer.tiles[coord].offset_y == pytest.approx(-12.0)
