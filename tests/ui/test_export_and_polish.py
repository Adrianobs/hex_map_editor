"""Testes de UI reais para Exportação JSON/PNG e Polimento de Toolbar/Atalhos."""

from __future__ import annotations

import json
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QImage
from pytestqt.qtbot import QtBot

from core.map_model import PlacedTile, load_map, validate_map_dict
from editor.app import EditorMainWindow


def test_export_json_from_main_window_dialog(qtbot: QtBot, tmp_path: Path) -> None:
    window = EditorMainWindow()
    qtbot.addWidget(window)
    window.show()
    qtbot.waitExposed(window)

    window.map_data.set_tile(
        "ground",
        1,
        1,
        PlacedTile(tileset_id="terrain.png", tile_id="0", anchor="center"),
    )
    window.map_data.set_tile(
        "objects",
        2,
        2,
        PlacedTile(
            tileset_id="props.png",
            tile_id="7",
            scale=1.3,
            offset_x=2.0,
            offset_y=-4.0,
            anchor="bottom_center",
        ),
    )

    window.export_action.trigger()
    dialog = window.export_dialog
    assert dialog is not None
    qtbot.waitExposed(dialog)

    dialog.set_format("json")
    assert not dialog.png_options_group.isEnabled()

    target = tmp_path / "exported_map.json"
    dialog.set_output_path(target)
    qtbot.mouseClick(dialog.export_button, Qt.MouseButton.LeftButton)

    assert target.exists()
    raw = json.loads(target.read_text(encoding="utf-8"))
    validate_map_dict(raw)

    reloaded = load_map(target)
    assert reloaded.get_tile("ground", 1, 1) is not None
    obj = reloaded.get_tile("objects", 2, 2)
    assert obj is not None
    assert obj.scale == 1.3
    assert obj.anchor == "bottom_center"


def test_export_png_transparent_and_solid_from_dialog(
    qtbot: QtBot,
    tmp_path: Path,
) -> None:
    window = EditorMainWindow()
    qtbot.addWidget(window)
    window.show()
    qtbot.waitExposed(window)

    window.map_data.set_tile(
        "ground",
        2,
        2,
        PlacedTile(tileset_id="terrain.png", tile_id="0"),
    )

    window.export_action.trigger()
    dialog = window.export_dialog
    assert dialog is not None
    qtbot.waitExposed(dialog)

    dialog.set_format("png")
    assert dialog.png_options_group.isEnabled()
    dialog.transparent_bg_checkbox.setChecked(True)
    dialog.include_grid_checkbox.setChecked(False)

    transparent_path = tmp_path / "map_transparent.png"
    dialog.set_output_path(transparent_path)
    qtbot.mouseClick(dialog.export_button, Qt.MouseButton.LeftButton)

    assert transparent_path.exists()
    img_transparent = QImage(str(transparent_path))
    assert not img_transparent.isNull()
    assert img_transparent.width() > 0
    assert img_transparent.height() > 0
    assert img_transparent.pixelColor(0, 0).alpha() == 0

    window.export_action.trigger()
    dialog = window.export_dialog
    assert dialog is not None
    qtbot.waitExposed(dialog)

    dialog.set_format("png")
    dialog.transparent_bg_checkbox.setChecked(False)
    assert dialog.bg_color_button.isEnabled()
    expected_bg = QColor(32, 64, 96, 255)
    dialog.set_background_color(expected_bg)
    dialog.include_grid_checkbox.setChecked(True)

    solid_path = tmp_path / "map_solid.png"
    dialog.set_output_path(solid_path)
    qtbot.mouseClick(dialog.export_button, Qt.MouseButton.LeftButton)

    assert solid_path.exists()
    img_solid = QImage(str(solid_path))
    assert not img_solid.isNull()
    corner = img_solid.pixelColor(0, 0)
    assert corner.alpha() == 255
    assert (corner.red(), corner.green(), corner.blue()) == (32, 64, 96)


def test_toolbar_tooltips_and_shortcuts(qtbot: QtBot) -> None:
    window = EditorMainWindow()
    qtbot.addWidget(window)
    window.show()
    qtbot.waitExposed(window)

    toolbar_actions = window.toolbar.actions()
    required_actions = [
        window.brush_action,
        window.eraser_action,
        window.eyedropper_action,
        window.bucket_action,
        window.select_action,
        window.copy_action,
        window.paste_action,
        window.undo_action,
        window.redo_action,
        window.toggle_grid_action,
        window.export_action,
    ]
    for action in required_actions:
        assert action in toolbar_actions
        assert action.toolTip().strip() != ""

    qtbot.keyClick(window, Qt.Key.Key_E)
    assert window.active_tool == "eraser"

    qtbot.keyClick(window, Qt.Key.Key_F)
    assert window.active_tool == "bucket"

    qtbot.keyClick(window, Qt.Key.Key_B)
    assert window.active_tool == "brush"

    initial_grid = window.canvas.show_grid
    qtbot.keyClick(window, Qt.Key.Key_G)
    assert window.canvas.show_grid is (not initial_grid)
    qtbot.keyClick(window, Qt.Key.Key_G)
    assert window.canvas.show_grid is initial_grid

    center = window.canvas.hex_to_screen(1, 1).toPoint()
    qtbot.mouseClick(window.canvas, Qt.MouseButton.LeftButton, pos=center)
    assert window.map_data.get_tile("ground", 1, 1) is not None
    assert window.history.can_undo

    qtbot.keyClick(window, Qt.Key.Key_Z, Qt.KeyboardModifier.ControlModifier)
    assert window.map_data.get_tile("ground", 1, 1) is None
    assert window.history.can_redo

    qtbot.keyClick(window, Qt.Key.Key_Y, Qt.KeyboardModifier.ControlModifier)
    assert window.map_data.get_tile("ground", 1, 1) is not None
