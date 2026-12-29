"""Testes de UI real (pytest-qt) para ferramentas básicas e Undo/Redo."""

from __future__ import annotations

from PySide6.QtCore import QPoint, Qt
from pytestqt.qtbot import QtBot

from core.autotile import BIT_EAST, BIT_WEST
from core.map_model import PlacedTile
from editor.app import EditorMainWindow


def _hex_center_point(window: EditorMainWindow, q: int, r: int) -> QPoint:
    pos = window.canvas.hex_to_screen(q, r)
    return QPoint(round(pos.x()), round(pos.y()))


def test_toolbar_actions_and_tool_exclusivity(qtbot: QtBot) -> None:
    window = EditorMainWindow()
    qtbot.addWidget(window)
    window.show()
    qtbot.waitExposed(window)

    toolbar_actions = window.toolbar.actions()
    assert window.brush_action in toolbar_actions
    assert window.eraser_action in toolbar_actions
    assert window.eyedropper_action in toolbar_actions
    assert window.undo_action in toolbar_actions
    assert window.redo_action in toolbar_actions

    assert window.undo_action.isEnabled() is False
    assert window.redo_action.isEnabled() is False
    assert window.active_tool == "brush"
    assert window.brush_action.isChecked() is True

    qtbot.keyClick(window, Qt.Key.Key_E)
    assert window.active_tool == "eraser"
    assert window.eraser_action.isChecked() is True
    assert window.brush_action.isChecked() is False
    assert window.eyedropper_action.isChecked() is False

    qtbot.keyClick(window, Qt.Key.Key_I)
    assert window.active_tool == "eyedropper"
    assert window.eyedropper_action.isChecked() is True
    assert window.eraser_action.isChecked() is False

    qtbot.keyClick(window, Qt.Key.Key_B)
    assert window.active_tool == "brush"
    assert window.brush_action.isChecked() is True


def test_brush_drag_stroke_undo_and_redo(qtbot: QtBot) -> None:
    window = EditorMainWindow()
    qtbot.addWidget(window)
    window.show()
    qtbot.waitExposed(window)

    window.canvas.set_pan(200.0, 180.0)
    qtbot.keyClick(window, Qt.Key.Key_B)

    coords = [(1, 1), (2, 1), (3, 1)]
    p0 = _hex_center_point(window, *coords[0])
    p1 = _hex_center_point(window, *coords[1])
    p2 = _hex_center_point(window, *coords[2])

    qtbot.mousePress(window.canvas, Qt.MouseButton.LeftButton, pos=p0)
    qtbot.mouseMove(window.canvas, pos=p1)
    qtbot.mouseMove(window.canvas, pos=p2)
    qtbot.mouseRelease(window.canvas, Qt.MouseButton.LeftButton, pos=p2)

    for q, r in coords:
        assert window.map_data.get_tile("ground", q, r) is not None

    assert window.history.undo_count == 1
    assert window.undo_action.isEnabled() is True
    assert window.redo_action.isEnabled() is False

    # 1 único Ctrl+Z desfaz todo o arraste
    qtbot.keyClick(window, Qt.Key.Key_Z, Qt.KeyboardModifier.ControlModifier)
    for q, r in coords:
        assert window.map_data.get_tile("ground", q, r) is None
    assert window.undo_action.isEnabled() is False
    assert window.redo_action.isEnabled() is True

    # 1 único Ctrl+Y refaz todo o arraste
    qtbot.keyClick(window, Qt.Key.Key_Y, Qt.KeyboardModifier.ControlModifier)
    for q, r in coords:
        assert window.map_data.get_tile("ground", q, r) is not None
    assert window.undo_action.isEnabled() is True
    assert window.redo_action.isEnabled() is False


def test_eraser_recalculates_autotile_neighbors_and_undo_restores(
    qtbot: QtBot,
) -> None:
    window = EditorMainWindow()
    qtbot.addWidget(window)
    window.show()
    qtbot.waitExposed(window)

    window.canvas.set_pan(240.0, 200.0)
    window.set_active_tile_template(
        PlacedTile(
            tileset_id="auto_ts",
            tile_id="0",
            asset_kind="autotile",
            asset_file="water.png",
            tile_index=0,
        )
    )

    # Pinta 3 autotiles em linha: (1, 1), (2, 1), (3, 1)
    qtbot.keyClick(window, Qt.Key.Key_B)
    p1 = _hex_center_point(window, 1, 1)
    p2 = _hex_center_point(window, 2, 1)
    p3 = _hex_center_point(window, 3, 1)

    qtbot.mousePress(window.canvas, Qt.MouseButton.LeftButton, pos=p1)
    qtbot.mouseMove(window.canvas, pos=p2)
    qtbot.mouseMove(window.canvas, pos=p3)
    qtbot.mouseRelease(window.canvas, Qt.MouseButton.LeftButton, pos=p3)

    left_tile = window.map_data.get_tile("ground", 1, 1)
    center_tile = window.map_data.get_tile("ground", 2, 1)
    right_tile = window.map_data.get_tile("ground", 3, 1)
    assert left_tile is not None and left_tile.autotile_mask == BIT_EAST
    assert center_tile is not None and center_tile.autotile_mask == (
        BIT_EAST | BIT_WEST
    )
    assert right_tile is not None and right_tile.autotile_mask == BIT_WEST

    # Seleciona Borracha (E) e apaga o hexágono central (2, 1)
    qtbot.keyClick(window, Qt.Key.Key_E)
    qtbot.mouseClick(window.canvas, Qt.MouseButton.LeftButton, pos=p2)

    assert window.map_data.get_tile("ground", 2, 1) is None
    left_after = window.map_data.get_tile("ground", 1, 1)
    right_after = window.map_data.get_tile("ground", 3, 1)
    assert left_after is not None and left_after.autotile_mask == 0
    assert right_after is not None and right_after.autotile_mask == 0

    # Ctrl+Z restaura (2, 1) e as máscaras dos vizinhos
    qtbot.keyClick(window, Qt.Key.Key_Z, Qt.KeyboardModifier.ControlModifier)
    left_restored = window.map_data.get_tile("ground", 1, 1)
    center_restored = window.map_data.get_tile("ground", 2, 1)
    right_restored = window.map_data.get_tile("ground", 3, 1)
    assert left_restored is not None and left_restored.autotile_mask == BIT_EAST
    assert center_restored is not None and center_restored.autotile_mask == (
        BIT_EAST | BIT_WEST
    )
    assert right_restored is not None and right_restored.autotile_mask == BIT_WEST


def test_eyedropper_tool_and_alt_click_capture_asset(qtbot: QtBot) -> None:
    window = EditorMainWindow()
    qtbot.addWidget(window)
    window.show()
    qtbot.waitExposed(window)

    window.canvas.set_pan(220.0, 180.0)
    custom_tile = PlacedTile(
        tileset_id="decor_ts",
        tile_id="7",
        asset_kind="tile",
        asset_file="flowers.png",
        tile_index=7,
    )
    window.map_data.set_tile("ground", 2, 2, custom_tile)

    picked_signals: list[PlacedTile] = []
    window.active_tile_changed.connect(picked_signals.append)

    # Ferramenta Conta-gotas (I)
    qtbot.keyClick(window, Qt.Key.Key_I)
    pt = _hex_center_point(window, 2, 2)
    qtbot.mouseClick(window.canvas, Qt.MouseButton.LeftButton, pos=pt)

    assert window.active_tile_template.asset_kind == "tile"
    assert window.active_tile_template.asset_file == "flowers.png"
    assert window.active_tile_template.tile_index == 7
    assert len(picked_signals) == 1
    assert window.undo_action.isEnabled() is False

    # Alt+Clique estando com Pincel ativo também captura sem alterar o mapa
    upper_tile = PlacedTile(
        tileset_id="obj_ts",
        tile_id="3",
        asset_kind="tile",
        asset_file="tree.png",
        tile_index=3,
        anchor="bottom_center",
    )
    window.map_data.set_tile("objects", 3, 2, upper_tile)
    qtbot.keyClick(window, Qt.Key.Key_B)
    pt_upper = _hex_center_point(window, 3, 2)
    qtbot.mouseClick(
        window.canvas,
        Qt.MouseButton.LeftButton,
        Qt.KeyboardModifier.AltModifier,
        pt_upper,
    )

    assert window.active_tile_template.asset_file == "tree.png"
    assert window.active_tile_template.tile_index == 3
    assert window.map_data.get_tile("ground", 3, 2) is None
    assert window.undo_action.isEnabled() is False


def test_locked_layer_blocks_brush_and_eraser(qtbot: QtBot) -> None:
    window = EditorMainWindow()
    qtbot.addWidget(window)
    window.show()
    qtbot.waitExposed(window)

    window.canvas.set_pan(220.0, 180.0)
    existing = PlacedTile(
        tileset_id="base",
        tile_id="1",
        asset_kind="tile",
        asset_file="stone.png",
        tile_index=1,
    )
    window.map_data.set_tile("ground", 2, 2, existing)
    ground_layer = window.map_data.get_layer("ground")
    assert ground_layer is not None
    ground_layer.locked = True

    # Pincel não altera célula vazia
    qtbot.keyClick(window, Qt.Key.Key_B)
    pt_empty = _hex_center_point(window, 1, 1)
    qtbot.mouseClick(window.canvas, Qt.MouseButton.LeftButton, pos=pt_empty)
    assert window.map_data.get_tile("ground", 1, 1) is None

    # Borracha não apaga célula existente
    qtbot.keyClick(window, Qt.Key.Key_E)
    pt_existing = _hex_center_point(window, 2, 2)
    qtbot.mouseClick(window.canvas, Qt.MouseButton.LeftButton, pos=pt_existing)
    assert window.map_data.get_tile("ground", 2, 2) == existing

    assert window.undo_action.isEnabled() is False
    assert window.history.undo_count == 0
