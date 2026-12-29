"""Testes unitários para o histórico transacional em core/history.py."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

from core.autotile import (
    BIT_EAST,
    BIT_WEST,
    update_cell_and_neighbors,
)
from core.history import (
    BatchTileCommand,
    LayerTilesCommand,
    TileChange,
    TileDelta,
    UndoRedoStack,
)
from core.map_model import HexMap, PlacedTile


def _make_tile(tile_id: str = "0", asset_file: str = "grass.png") -> PlacedTile:
    return PlacedTile(
        tileset_id="ts_base",
        tile_id=tile_id,
        asset_kind="tile",
        asset_file=asset_file,
        tile_index=int(tile_id) if tile_id.isdigit() else 0,
    )


def _make_autotile(asset_file: str = "water_auto.png") -> PlacedTile:
    return PlacedTile(
        tileset_id="ts_auto",
        tile_id="0",
        asset_kind="autotile",
        asset_file=asset_file,
        tile_index=0,
    )


def test_initial_state_and_clear() -> None:
    hex_map = HexMap.create_default()
    stack = UndoRedoStack(hex_map)

    assert stack.can_undo is False
    assert stack.can_redo is False
    assert stack.undo() is False
    assert stack.redo() is False

    cmd = LayerTilesCommand(
        layer_id="ground",
        changes={(0, 0): TileChange(before=None, after=_make_tile("1"))},
    )
    assert stack.push(cmd) is True
    assert stack.can_undo is True
    assert stack.can_redo is False

    stack.clear()
    assert stack.can_undo is False
    assert stack.can_redo is False
    assert stack.undo_count == 0
    assert stack.redo_count == 0


def test_push_undo_redo_and_redo_invalidation() -> None:
    hex_map = HexMap.create_default()
    stack = UndoRedoStack(hex_map)
    t1 = _make_tile("1")
    t2 = _make_tile("2")
    t3 = _make_tile("3")

    cmd1 = BatchTileCommand(
        layer_id="ground",
        changes={(1, 1): TileDelta(before=None, after=t1)},
    )
    cmd2 = BatchTileCommand(
        layer_id="ground",
        changes={(1, 1): TileDelta(before=t1, after=t2)},
    )
    stack.push(cmd1)
    stack.push(cmd2)
    assert hex_map.get_tile("ground", 1, 1) == t2

    assert stack.undo() is True
    assert hex_map.get_tile("ground", 1, 1) == t1
    assert stack.can_redo is True

    # Novo comando após undo limpa a pilha de redo
    cmd3 = LayerTilesCommand(
        layer_id="ground",
        changes={(1, 1): TileChange(before=t1, after=t3)},
    )
    stack.push(cmd3)
    assert stack.can_redo is False
    assert stack.redo() is False
    assert hex_map.get_tile("ground", 1, 1) == t3

    assert stack.undo() is True
    assert hex_map.get_tile("ground", 1, 1) == t1
    assert stack.undo() is True
    assert hex_map.get_tile("ground", 1, 1) is None

    assert stack.redo() is True
    assert hex_map.get_tile("ground", 1, 1) == t1
    assert stack.redo() is True
    assert hex_map.get_tile("ground", 1, 1) == t3


def test_max_size_discards_oldest_entries() -> None:
    hex_map = HexMap.create_default()
    stack = UndoRedoStack(hex_map, max_size=3)

    for idx in range(5):
        cmd = LayerTilesCommand(
            layer_id="ground",
            changes={(idx, 0): TileChange(before=None, after=_make_tile(str(idx)))},
        )
        stack.push(cmd)

    assert stack.undo_count == 3

    undone = 0
    while stack.undo():
        undone += 1

    assert undone == 3
    # Os 2 primeiros comandos (0,0) e (1,0) foram descartados do histórico
    assert hex_map.get_tile("ground", 0, 0) is not None
    assert hex_map.get_tile("ground", 1, 0) is not None
    assert hex_map.get_tile("ground", 2, 0) is None
    assert hex_map.get_tile("ground", 3, 0) is None
    assert hex_map.get_tile("ground", 4, 0) is None


def test_transaction_groups_multiple_cells_into_single_entry() -> None:
    hex_map = HexMap.create_default()
    layer = hex_map.get_layer("ground")
    assert layer is not None
    stack = UndoRedoStack(hex_map)

    coords = [(0, 0), (1, 0), (2, 0), (2, 1)]
    tile = _make_tile("5")

    stack.begin_transaction("Pintar traço", layer=layer)
    for q, r in coords:
        before = layer.tiles.get((q, r))
        layer.tiles[(q, r)] = _make_tile("5")
        stack.record_tile_change(layer, q, r, before, layer.tiles[(q, r)])
    committed = stack.commit_transaction()

    assert committed is not None
    assert stack.undo_count == 1
    for q, r in coords:
        assert hex_map.get_tile("ground", q, r) == tile

    assert stack.undo() is True
    assert stack.undo_count == 0
    for q, r in coords:
        assert hex_map.get_tile("ground", q, r) is None

    assert stack.redo() is True
    for q, r in coords:
        assert hex_map.get_tile("ground", q, r) == tile


def test_empty_and_cancelled_transactions_do_not_push() -> None:
    hex_map = HexMap.create_default()
    layer = hex_map.get_layer("ground")
    assert layer is not None
    stack = UndoRedoStack(hex_map)

    # Transação vazia
    stack.begin_transaction("Vazia", layer=layer)
    assert stack.commit_transaction() is None
    assert stack.can_undo is False

    # Transação que volta ao estado original
    t1 = _make_tile("1")
    stack.begin_transaction("Sem efeito", layer=layer)
    stack.record_tile_change(layer, 0, 0, None, t1)
    stack.record_tile_change(layer, 0, 0, t1, None)
    assert stack.commit_transaction() is None
    assert stack.can_undo is False

    # Transação cancelada
    stack.begin_transaction("Cancelada", layer=layer)
    stack.record_tile_change(layer, 0, 0, None, t1)
    stack.cancel_transaction()
    assert stack.in_transaction is False
    assert stack.can_undo is False


def test_autotile_mask_recalculated_on_undo_and_redo() -> None:
    hex_map = HexMap.create_default()
    layer = hex_map.get_layer("ground")
    assert layer is not None
    stack = UndoRedoStack(hex_map)

    # Pinta dois autotiles adjacentes: (0, 0) e (1, 0) [Leste]
    stack.begin_transaction("Pintar autotiles", layer=layer)
    for coord in ((0, 0), (1, 0)):
        before = layer.tiles.get(coord)
        layer.tiles[coord] = _make_autotile()
        update_cell_and_neighbors(layer, coord[0], coord[1])
        stack.record_tile_change(layer, coord[0], coord[1], before, layer.tiles[coord])
    stack.commit_transaction()

    t_left = hex_map.get_tile("ground", 0, 0)
    t_right = hex_map.get_tile("ground", 1, 0)
    assert t_left is not None and t_left.autotile_mask == BIT_EAST
    assert t_right is not None and t_right.autotile_mask == BIT_WEST

    # Apaga (1, 0) via comando
    erase_cmd = LayerTilesCommand(
        layer_id="ground",
        changes={(1, 0): TileChange(before=t_right, after=None)},
    )
    stack.push(erase_cmd)
    assert hex_map.get_tile("ground", 1, 0) is None
    t_left_after_erase = hex_map.get_tile("ground", 0, 0)
    assert t_left_after_erase is not None
    assert t_left_after_erase.autotile_mask == 0

    # Undo da borracha restaura (1, 0) e a máscara de (0, 0)
    assert stack.undo() is True
    t_left_restored = hex_map.get_tile("ground", 0, 0)
    t_right_restored = hex_map.get_tile("ground", 1, 0)
    assert t_left_restored is not None and t_left_restored.autotile_mask == BIT_EAST
    assert t_right_restored is not None and t_right_restored.autotile_mask == BIT_WEST

    # Redo da borracha remove (1, 0) novamente e zera a máscara de (0, 0)
    assert stack.redo() is True
    assert hex_map.get_tile("ground", 1, 0) is None
    t_left_redone = hex_map.get_tile("ground", 0, 0)
    assert t_left_redone is not None and t_left_redone.autotile_mask == 0


def test_locked_layer_raises_permission_error_without_mutation() -> None:
    hex_map = HexMap.create_default()
    layer = hex_map.get_layer("ground")
    assert layer is not None
    layer.locked = True

    stack = UndoRedoStack(hex_map)
    cmd = LayerTilesCommand(
        layer_id="ground",
        changes={(0, 0): TileChange(before=None, after=_make_tile("1"))},
    )

    with pytest.raises(PermissionError):
        stack.push(cmd)

    assert hex_map.get_tile("ground", 0, 0) is None
    assert stack.can_undo is False


def test_core_history_has_no_gui_imports() -> None:
    history_path = Path(__file__).resolve().parents[2] / "core" / "history.py"
    tree = ast.parse(history_path.read_text(encoding="utf-8"))
    forbidden_roots = {"PySide6", "PyQt5", "PyQt6", "editor"}

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                root = alias.name.split(".")[0]
                assert root not in forbidden_roots
        elif isinstance(node, ast.ImportFrom) and node.module:
            root = node.module.split(".")[0]
            assert root not in forbidden_roots
