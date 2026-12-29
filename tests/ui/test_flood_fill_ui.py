"""Testes de UI real (pytest-qt) para a ferramenta Balde em Lote (Flood Fill)."""

from __future__ import annotations

from PySide6.QtCore import QPoint, Qt
from pytestqt.qtbot import QtBot

from core.autotile import compute_autotile_mask, update_region_autotiles
from core.hex_math import hex_neighbors
from core.map_model import HexMap, PlacedTile
from editor.app import EditorMainWindow


def _hex_center_point(window: EditorMainWindow, q: int, r: int) -> QPoint:
    pos = window.canvas.hex_to_screen(q, r)
    return QPoint(round(pos.x()), round(pos.y()))


def test_bucket_toolbar_action_tooltip_and_shortcut_f(qtbot: QtBot) -> None:
    window = EditorMainWindow()
    qtbot.addWidget(window)
    window.show()
    qtbot.waitExposed(window)

    assert window.bucket_action in window.toolbar.actions()
    assert "F" in window.bucket_action.toolTip()
    assert window.active_tool == "brush"

    qtbot.keyClick(window, Qt.Key.Key_F)
    assert window.active_tool == "bucket"
    assert window.bucket_action.isChecked() is True
    assert window.brush_action.isChecked() is False

    qtbot.keyClick(window, Qt.Key.Key_B)
    assert window.active_tool == "brush"
    assert window.bucket_action.isChecked() is False


def test_bucket_click_fills_enclosed_region_and_single_ctrl_z_ctrl_y(
    qtbot: QtBot,
) -> None:
    window = EditorMainWindow()
    qtbot.addWidget(window)
    window.show()
    qtbot.waitExposed(window)

    # Mapa 5x5 para garantir visibilidade confortável no canvas
    hex_map = HexMap.create_default(width=5, height=5)
    layer = hex_map.get_layer("ground")
    assert layer is not None

    # Cerca o centro (2, 2) com seus 6 vizinhos diretos de pedra
    border_coords = set(hex_neighbors(2, 2))
    for coord in border_coords:
        layer.tiles[coord] = PlacedTile(
            tileset_id="stone.png",
            tile_id="0",
            asset_kind="autotile",
            asset_file="stone.png",
            tile_index=None,
        )
    update_region_autotiles(layer, border_coords)

    window.set_map(hex_map)
    window.canvas.set_pan(200.0, 180.0)
    window.set_active_tile_template(
        PlacedTile(
            tileset_id="water.png",
            tile_id="0",
            asset_kind="autotile",
            asset_file="water.png",
            tile_index=None,
        )
    )

    # Seleciona o Balde pelo atalho real F
    qtbot.keyClick(window, Qt.Key.Key_F)
    assert window.active_tool == "bucket"

    # Clica na região externa vazia (0, 0) para preencher toda a área fora da cerca
    target_point = _hex_center_point(window, 0, 0)
    qtbot.mouseClick(window.canvas, Qt.MouseButton.LeftButton, pos=target_point)

    # Região externa tem 25 - 6 (borda) - 1 (centro (2, 2)) = 18 células
    filled_water = [
        coord
        for coord, tile in layer.tiles.items()
        if tile.asset_file == "water.png"
    ]
    assert len(filled_water) == 18
    assert (2, 2) not in layer.tiles
    for coord in filled_water:
        assert layer.tiles[coord].autotile_mask == compute_autotile_mask(layer, *coord)

    assert window.history.undo_count == 1
    assert window.undo_action.isEnabled() is True
    assert window.redo_action.isEnabled() is False

    # 1 único Ctrl+Z desfaz toda a região preenchida
    qtbot.keyClick(window, Qt.Key.Key_Z, Qt.KeyboardModifier.ControlModifier)
    for coord in filled_water:
        assert coord not in layer.tiles
    assert len(layer.tiles) == len(border_coords)
    assert window.history.undo_count == 0
    assert window.undo_action.isEnabled() is False
    assert window.redo_action.isEnabled() is True

    # 1 único Ctrl+Y refaz toda a região preenchida
    qtbot.keyClick(window, Qt.Key.Key_Y, Qt.KeyboardModifier.ControlModifier)
    for coord in filled_water:
        tile = layer.tiles.get(coord)
        assert tile is not None
        assert tile.asset_file == "water.png"
        assert tile.autotile_mask == compute_autotile_mask(layer, *coord)
    assert window.history.undo_count == 1
    assert window.undo_action.isEnabled() is True
    assert window.redo_action.isEnabled() is False
