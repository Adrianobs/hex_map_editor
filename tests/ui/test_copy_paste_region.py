"""Testes reais de UI para Seleção, Copiar e Colar Região (013)."""

from __future__ import annotations

from PySide6.QtCore import QPoint, Qt
from pytestqt.qtbot import QtBot

from core.map_model import PlacedTile
from editor.app import EditorMainWindow


def _drag_select_cells(
    qtbot: QtBot,
    window: EditorMainWindow,
    start_coord: tuple[int, int],
    end_coord: tuple[int, int],
) -> None:
    """Simula clique + arraste real no canvas entre duas células hexagonais."""
    p0 = window.canvas.hex_to_screen(*start_coord)
    p1 = window.canvas.hex_to_screen(*end_coord)
    start_pt = QPoint(int(round(p0.x())) - 8, int(round(p0.y())) - 8)
    end_pt = QPoint(int(round(p1.x())) + 8, int(round(p1.y())) + 8)

    qtbot.mousePress(window.canvas, Qt.MouseButton.LeftButton, pos=start_pt)
    qtbot.mouseMove(window.canvas, pos=end_pt)
    qtbot.mouseRelease(window.canvas, Qt.MouseButton.LeftButton, pos=end_pt)


def test_select_region_and_clear_with_esc(qtbot: QtBot) -> None:
    window = EditorMainWindow()
    qtbot.addWidget(window)
    window.show()
    qtbot.waitExposed(window)

    window.canvas.set_pan(120.0, 120.0)
    window.set_active_tool("select")

    _drag_select_cells(qtbot, window, (1, 1), (2, 1))
    assert (1, 1) in window.canvas.selected_region
    assert (2, 1) in window.canvas.selected_region

    window.canvas.setFocus()
    qtbot.keyClick(window.canvas, Qt.Key.Key_Escape)
    assert len(window.canvas.selected_region) == 0


def test_copy_paste_undo_redo_via_shortcuts(qtbot: QtBot) -> None:
    window = EditorMainWindow()
    qtbot.addWidget(window)
    window.show()
    qtbot.waitExposed(window)

    window.canvas.set_pan(140.0, 140.0)
    window.set_active_layer("objects")
    layer = window.map_data.get_layer("objects")
    assert layer is not None

    base_tile = PlacedTile(
        tileset_id="props.png",
        tile_id="1",
        asset_kind="tile",
        asset_file="props.png",
        tile_index=1,
        scale=1.0,
        offset_x=0.0,
        offset_y=0.0,
        anchor="center",
    )
    scaled_obj = PlacedTile(
        tileset_id="trees.png",
        tile_id="2",
        asset_kind="tile",
        asset_file="trees.png",
        tile_index=2,
        scale=1.6,
        offset_x=4.0,
        offset_y=-6.0,
        anchor="bottom_center",
    )
    layer.tiles[(1, 1)] = base_tile
    layer.tiles[(2, 1)] = scaled_obj
    window.canvas.update()

    window.set_active_tool("select")
    _drag_select_cells(qtbot, window, (1, 1), (2, 1))
    assert {(1, 1), (2, 1)}.issubset(window.canvas.selected_region)

    # Ctrl+C copia a região selecionada
    qtbot.keyClick(window, Qt.Key.Key_C, Qt.KeyboardModifier.ControlModifier)
    assert not window.clipboard.is_empty

    # Seleciona a célula destino (4, 3) no canvas e pressiona Ctrl+V
    target_pt = window.canvas.hex_to_screen(4, 3)
    qtbot.mouseClick(
        window.canvas,
        Qt.MouseButton.LeftButton,
        pos=QPoint(int(round(target_pt.x())), int(round(target_pt.y()))),
    )
    assert window.canvas.hovered_hex == (4, 3)

    qtbot.keyClick(window, Qt.Key.Key_V, Qt.KeyboardModifier.ControlModifier)

    assert (4, 3) in layer.tiles
    assert (5, 3) in layer.tiles
    pasted_obj = layer.tiles[(5, 3)]
    assert pasted_obj.scale == 1.6
    assert pasted_obj.offset_x == 4.0
    assert pasted_obj.offset_y == -6.0
    assert pasted_obj.anchor == "bottom_center"
    assert window.history.undo_count == 1

    # 1 único Ctrl+Z desfaz toda a colagem
    qtbot.keyClick(window, Qt.Key.Key_Z, Qt.KeyboardModifier.ControlModifier)
    assert (4, 3) not in layer.tiles
    assert (5, 3) not in layer.tiles

    # 1 único Ctrl+Y refaz toda a colagem
    qtbot.keyClick(window, Qt.Key.Key_Y, Qt.KeyboardModifier.ControlModifier)
    assert (4, 3) in layer.tiles
    assert (5, 3) in layer.tiles
    assert layer.tiles[(5, 3)].scale == 1.6
    assert layer.tiles[(5, 3)].offset_x == 4.0
    assert layer.tiles[(5, 3)].offset_y == -6.0


def test_paste_blocked_on_locked_layer_ui(qtbot: QtBot) -> None:
    window = EditorMainWindow()
    qtbot.addWidget(window)
    window.show()
    qtbot.waitExposed(window)

    window.canvas.set_pan(140.0, 140.0)
    layer = window.map_data.get_layer("ground")
    assert layer is not None

    layer.tiles[(1, 1)] = PlacedTile(
        tileset_id="ground.png",
        tile_id="0",
        asset_kind="tile",
        asset_file="ground.png",
        tile_index=0,
    )
    window.set_active_tool("select")
    _drag_select_cells(qtbot, window, (1, 1), (1, 1))
    qtbot.keyClick(window, Qt.Key.Key_C, Qt.KeyboardModifier.ControlModifier)
    assert not window.clipboard.is_empty

    layer.locked = True
    target_pt = window.canvas.hex_to_screen(3, 2)
    qtbot.mouseClick(
        window.canvas,
        Qt.MouseButton.LeftButton,
        pos=QPoint(int(round(target_pt.x())), int(round(target_pt.y()))),
    )
    qtbot.keyClick(window, Qt.Key.Key_V, Qt.KeyboardModifier.ControlModifier)

    assert (3, 2) not in layer.tiles
    assert window.history.undo_count == 0
