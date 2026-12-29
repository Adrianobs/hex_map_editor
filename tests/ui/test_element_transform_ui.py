"""Testes de interface real (pytest-qt) para transformação individual de elementos."""

from __future__ import annotations

import pytest
from PySide6.QtCore import Qt

from core.map_model import PlacedTile
from editor.app import EditorMainWindow


def _click_hex(qtbot, window: EditorMainWindow, q: int, r: int) -> None:
    pt = window.canvas.hex_to_screen(q, r).toPoint()
    qtbot.mouseClick(window.canvas, Qt.MouseButton.LeftButton, pos=pt)


def _setup_object_on_map(
    window: EditorMainWindow,
    coord: tuple[int, int] = (2, 2),
) -> PlacedTile:
    window.set_active_layer("objects")
    layer = window.map_data.get_layer("objects")
    assert layer is not None
    tile = PlacedTile(
        tileset_id="props",
        tile_id="oak_tree",
        asset_kind="tile",
        asset_file="oak_tree.png",
        tile_index=0,
        anchor="bottom_center",
        scale=1.0,
        offset_x=0.0,
        offset_y=0.0,
    )
    layer.tiles[coord] = tile
    window.canvas.update()
    return tile


def test_inspector_hidden_initially_and_toggles_with_selection(qtbot) -> None:
    window = EditorMainWindow()
    qtbot.addWidget(window)
    window.show()
    qtbot.waitExposed(window)

    assert not window.transform_inspector.isVisible()
    assert window.canvas.selected_hex is None

    coord = (2, 2)
    _setup_object_on_map(window, coord)

    qtbot.keyClick(window, Qt.Key.Key_V)
    assert window.active_tool == "select"
    assert window.select_action.isChecked()

    _click_hex(qtbot, window, *coord)
    assert window.canvas.selected_hex == coord
    assert window.transform_inspector.isVisible()
    assert window.transform_inspector.scale_slider.isEnabled()
    assert window.transform_inspector.scale_spin.value() == pytest.approx(1.0)
    assert window.transform_inspector.offset_x_spin.value() == pytest.approx(0.0)
    assert window.transform_inspector.offset_y_spin.value() == pytest.approx(0.0)
    assert "(2, 2)" in window.transform_inspector.selection_info_label.text()

    # Clicar em célula vazia limpa a seleção e oculta o inspetor
    _click_hex(qtbot, window, 4, 4)
    assert window.canvas.selected_hex is None
    assert not window.transform_inspector.isVisible()


def test_slider_and_offsets_realtime_preview_and_single_step_undo_redo(qtbot) -> None:
    window = EditorMainWindow()
    qtbot.addWidget(window)
    window.show()
    qtbot.waitExposed(window)

    coord = (2, 2)
    _setup_object_on_map(window, coord)
    layer = window.map_data.get_layer("objects")
    assert layer is not None

    qtbot.keyClick(window, Qt.Key.Key_V)
    _click_hex(qtbot, window, *coord)
    assert window.transform_inspector.isVisible()

    # Arraste contínuo do slider deve gerar apenas 1 entrada no histórico
    slider = window.transform_inspector.scale_slider
    slider.sliderPressed.emit()
    slider.setValue(120)
    assert layer.tiles[coord].scale == pytest.approx(1.2)
    slider.setValue(150)
    assert layer.tiles[coord].scale == pytest.approx(1.5)
    slider.setValue(180)
    assert layer.tiles[coord].scale == pytest.approx(1.8)
    assert window.transform_inspector.scale_spin.value() == pytest.approx(1.8)
    slider.sliderReleased.emit()

    assert window.history.undo_count == 1
    assert layer.tiles[coord].scale == pytest.approx(1.8)

    # Ajustar offset_x e offset_y via spinboxes
    window.transform_inspector.offset_x_spin.setValue(14.5)
    window.transform_inspector.offset_x_spin.editingFinished.emit()
    window.transform_inspector.offset_y_spin.setValue(-9.0)
    window.transform_inspector.offset_y_spin.editingFinished.emit()

    assert layer.tiles[coord].offset_x == pytest.approx(14.5)
    assert layer.tiles[coord].offset_y == pytest.approx(-9.0)
    assert window.history.undo_count == 3

    # Ctrl+Z desfaz offset_y, depois offset_x, depois todo o arraste de scale em 1 passo
    qtbot.keyClick(window, Qt.Key.Key_Z, Qt.KeyboardModifier.ControlModifier)
    assert layer.tiles[coord].offset_y == pytest.approx(0.0)
    qtbot.keyClick(window, Qt.Key.Key_Z, Qt.KeyboardModifier.ControlModifier)
    assert layer.tiles[coord].offset_x == pytest.approx(0.0)
    qtbot.keyClick(window, Qt.Key.Key_Z, Qt.KeyboardModifier.ControlModifier)
    assert layer.tiles[coord].scale == pytest.approx(1.0)
    assert window.transform_inspector.scale_spin.value() == pytest.approx(1.0)

    # Ctrl+Y reaplica o arraste de scale de uma só vez
    qtbot.keyClick(window, Qt.Key.Key_Y, Qt.KeyboardModifier.ControlModifier)
    assert layer.tiles[coord].scale == pytest.approx(1.8)
    assert window.transform_inspector.scale_spin.value() == pytest.approx(1.8)


def test_reset_transform_button_and_undo_redo(qtbot) -> None:
    window = EditorMainWindow()
    qtbot.addWidget(window)
    window.show()
    qtbot.waitExposed(window)

    coord = (2, 2)
    _setup_object_on_map(window, coord)
    layer = window.map_data.get_layer("objects")
    assert layer is not None

    qtbot.keyClick(window, Qt.Key.Key_V)
    _click_hex(qtbot, window, *coord)

    window.transform_inspector.scale_spin.setValue(2.0)
    window.transform_inspector.scale_spin.editingFinished.emit()
    window.transform_inspector.offset_x_spin.setValue(10.0)
    window.transform_inspector.offset_x_spin.editingFinished.emit()
    window.transform_inspector.offset_y_spin.setValue(-6.0)
    window.transform_inspector.offset_y_spin.editingFinished.emit()

    qtbot.mouseClick(window.transform_inspector.reset_button, Qt.MouseButton.LeftButton)

    assert layer.tiles[coord].scale == pytest.approx(1.0)
    assert layer.tiles[coord].offset_x == pytest.approx(0.0)
    assert layer.tiles[coord].offset_y == pytest.approx(0.0)
    assert window.transform_inspector.scale_spin.value() == pytest.approx(1.0)
    assert window.transform_inspector.offset_x_spin.value() == pytest.approx(0.0)
    assert window.transform_inspector.offset_y_spin.value() == pytest.approx(0.0)

    # Ctrl+Z desfaz o reset em 1 passo
    qtbot.keyClick(window, Qt.Key.Key_Z, Qt.KeyboardModifier.ControlModifier)
    assert layer.tiles[coord].scale == pytest.approx(2.0)
    assert layer.tiles[coord].offset_x == pytest.approx(10.0)
    assert layer.tiles[coord].offset_y == pytest.approx(-6.0)


def test_locked_layer_disables_transform_inspector_controls(qtbot) -> None:
    window = EditorMainWindow()
    qtbot.addWidget(window)
    window.show()
    qtbot.waitExposed(window)

    coord = (2, 2)
    _setup_object_on_map(window, coord)
    layer = window.map_data.get_layer("objects")
    assert layer is not None
    layer.locked = True

    qtbot.keyClick(window, Qt.Key.Key_V)
    _click_hex(qtbot, window, *coord)

    assert window.transform_inspector.isVisible()
    assert not window.transform_inspector.scale_slider.isEnabled()
    assert not window.transform_inspector.scale_spin.isEnabled()
    assert not window.transform_inspector.offset_x_spin.isEnabled()
    assert not window.transform_inspector.offset_y_spin.isEnabled()
    assert not window.transform_inspector.reset_button.isEnabled()
    assert layer.tiles[coord].scale == pytest.approx(1.0)
    assert window.history.undo_count == 0
