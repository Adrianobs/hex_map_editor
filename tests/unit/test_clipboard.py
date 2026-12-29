"""Testes unitários da área de transferência interna (core/clipboard.py)."""

from __future__ import annotations

from core.autotile import BIT_EAST, BIT_WEST, update_region_and_borders
from core.clipboard import (
    ClipboardItem,
    RegionClipboard,
    TileClipboard,
    copy_region,
    paste_region,
)
from core.history import UndoRedoStack
from core.map_model import HexMap, PlacedTile


def _make_tile(
    tile_id: str = "0",
    *,
    asset_kind: str = "tile",
    asset_file: str = "props.png",
    tile_index: int = 0,
    scale: float = 1.0,
    offset_x: float = 0.0,
    offset_y: float = 0.0,
    anchor: str = "center",
) -> PlacedTile:
    return PlacedTile(
        tileset_id=asset_file,
        tile_id=tile_id,
        asset_kind=asset_kind,  # type: ignore[arg-type]
        asset_file=asset_file,
        tile_index=tile_index,
        scale=scale,
        offset_x=offset_x,
        offset_y=offset_y,
        anchor=anchor,  # type: ignore[arg-type]
    )


def test_copy_preserves_relative_coords_and_attributes() -> None:
    hex_map = HexMap.create_default(width=8, height=8)
    layer = hex_map.get_layer("objects")
    assert layer is not None

    tree = _make_tile(
        "tree_1",
        asset_kind="tile",
        asset_file="trees.png",
        tile_index=3,
        scale=1.6,
        offset_x=12.5,
        offset_y=-8.0,
        anchor="bottom_center",
    )
    grass = _make_tile(
        "grass_0",
        asset_kind="autotile",
        asset_file="grass.png",
        tile_index=0,
        scale=1.0,
        offset_x=0.0,
        offset_y=0.0,
        anchor="center",
    )
    layer.tiles[(2, 3)] = grass
    layer.tiles[(4, 4)] = tree

    clipboard = TileClipboard()
    count = clipboard.copy_region(layer, [(2, 3), (3, 3), (4, 4)])

    assert count == 2
    assert not clipboard.is_empty
    assert clipboard.source_layer_id == "objects"

    by_offset = {(item.dq, item.dr): item.tile for item in clipboard.items}
    assert set(by_offset.keys()) == {(0, 0), (2, 1)}
    assert by_offset[(0, 0)] == grass
    assert by_offset[(2, 1)] == tree
    assert by_offset[(2, 1)].scale == 1.6
    assert by_offset[(2, 1)].offset_x == 12.5
    assert by_offset[(2, 1)].offset_y == -8.0
    assert by_offset[(2, 1)].anchor == "bottom_center"


def test_copy_is_defensive_against_source_mutation() -> None:
    hex_map = HexMap.create_default(width=6, height=6)
    layer = hex_map.get_layer("ground")
    assert layer is not None

    original = _make_tile("rock", scale=1.5, offset_x=4.0, offset_y=-6.0)
    layer.tiles[(1, 1)] = original

    clipboard = copy_region(layer, [(1, 1)])
    assert isinstance(clipboard, RegionClipboard)
    assert len(clipboard) == 1

    # Muta o tile original na camada e depois remove-o.
    original.scale = 0.5
    original.offset_x = 99.0
    layer.tiles.pop((1, 1))

    copied_item: ClipboardItem = clipboard.items[0]
    assert copied_item.tile.scale == 1.5
    assert copied_item.tile.offset_x == 4.0
    assert copied_item.tile.offset_y == -6.0


def test_paste_clips_out_of_bounds_cells() -> None:
    hex_map = HexMap.create_default(width=4, height=4)
    layer = hex_map.get_layer("ground")
    assert layer is not None

    for coord in ((0, 0), (1, 0), (0, 1), (1, 1)):
        layer.tiles[coord] = _make_tile(f"t_{coord[0]}_{coord[1]}")

    clipboard = copy_region(layer, [(0, 0), (1, 0), (0, 1), (1, 1)])
    history = UndoRedoStack(hex_map)

    clipboard.paste_region(hex_map, "ground", (3, 3), history=history)

    assert (3, 3) in layer.tiles
    assert (4, 3) not in layer.tiles
    assert (3, 4) not in layer.tiles
    assert (4, 4) not in layer.tiles
    assert history.undo_count == 1


def test_paste_respects_locked_layer() -> None:
    hex_map = HexMap.create_default(width=6, height=6)
    layer = hex_map.get_layer("ground")
    assert layer is not None

    layer.tiles[(0, 0)] = _make_tile("base")
    clipboard = copy_region(layer, [(0, 0)])
    history = UndoRedoStack(hex_map)

    layer.locked = True
    updated_method = clipboard.paste_region(hex_map, "ground", (2, 2), history=history)
    updated_func = paste_region(
        layer,
        clipboard,
        target_q=3,
        target_r=3,
        map_width=hex_map.width,
        map_height=hex_map.height,
        history_stack=history,
    )

    assert updated_method == {}
    assert updated_func == {}
    assert (2, 2) not in layer.tiles
    assert (3, 3) not in layer.tiles
    assert history.undo_count == 0


def test_paste_recalculates_autotiles_in_single_batch() -> None:
    hex_map = HexMap.create_default(width=8, height=8)
    layer = hex_map.get_layer("ground")
    assert layer is not None

    grass = _make_tile("0", asset_kind="autotile", asset_file="grass.png")
    # Bloco de origem em (0, 0) e (1, 0)
    layer.tiles[(0, 0)] = grass
    layer.tiles[(1, 0)] = _make_tile("0", asset_kind="autotile", asset_file="grass.png")
    # Autotile existente em (4, 2) que fará fronteira com o bloco colado em (2, 2) e (3, 2)
    layer.tiles[(4, 2)] = _make_tile("0", asset_kind="autotile", asset_file="grass.png")
    update_region_and_borders(layer, [(0, 0), (1, 0), (4, 2)])
    assert layer.tiles[(4, 2)].autotile_mask == 0

    clipboard = copy_region(layer, [(0, 0), (1, 0)])
    history = UndoRedoStack(hex_map)
    clipboard.paste_region(hex_map, "ground", (2, 2), history=history)

    assert layer.tiles[(2, 2)].autotile_mask == BIT_EAST
    assert layer.tiles[(3, 2)].autotile_mask == (BIT_WEST | BIT_EAST)
    assert layer.tiles[(4, 2)].autotile_mask == BIT_WEST
    assert history.undo_count == 1


def test_paste_undo_redo_single_history_entry() -> None:
    hex_map = HexMap.create_default(width=8, height=8)
    layer = hex_map.get_layer("objects")
    assert layer is not None

    existing = _make_tile(
        "old_prop",
        scale=0.8,
        offset_x=-2.0,
        offset_y=3.0,
        anchor="center",
    )
    src_a = _make_tile(
        "tree_a",
        scale=1.6,
        offset_x=4.0,
        offset_y=-6.0,
        anchor="bottom_center",
    )
    src_b = _make_tile(
        "tree_b",
        scale=1.2,
        offset_x=1.5,
        offset_y=-2.5,
        anchor="bottom_center",
    )

    layer.tiles[(0, 0)] = src_a
    layer.tiles[(1, 0)] = src_b
    layer.tiles[(3, 2)] = existing

    clipboard = copy_region(layer, [(0, 0), (1, 0)])
    history = UndoRedoStack(hex_map)

    clipboard.paste_region(hex_map, "objects", (3, 2), history=history)
    assert history.undo_count == 1
    assert layer.tiles[(3, 2)] == src_a
    assert layer.tiles[(4, 2)] == src_b

    assert history.undo() is True
    assert layer.tiles[(3, 2)] == existing
    assert (4, 2) not in layer.tiles

    assert history.redo() is True
    assert layer.tiles[(3, 2)] == src_a
    assert layer.tiles[(4, 2)] == src_b


def test_module_functions_copy_and_paste_region() -> None:
    hex_map = HexMap.create_default(width=6, height=6)
    layer = hex_map.get_layer("ground")
    assert layer is not None

    tile = _make_tile("stone", scale=1.4, offset_x=2.0, offset_y=-3.0)
    layer.tiles[(1, 1)] = tile

    clipboard = copy_region(layer, [(1, 1)])
    history = UndoRedoStack(hex_map)
    paste_region(
        layer,
        clipboard,
        target_q=3,
        target_r=2,
        map_width=hex_map.width,
        map_height=hex_map.height,
        history_stack=history,
    )

    assert layer.tiles[(3, 2)] == tile
    assert history.undo_count == 1
    assert history.undo() is True
    assert (3, 2) not in layer.tiles
