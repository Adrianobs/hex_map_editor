"""Testes reais de UI para HexMapCanvas integrado à EditorMainWindow com pytest-qt."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from PIL import Image
from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtGui import QMouseEvent, QWheelEvent
from PySide6.QtWidgets import QApplication
from pytestqt.qtbot import QtBot

from core.asset_catalog import scan_asset_catalog
from core.map_model import HexMap, PlacedTile
from editor.app import EditorMainWindow
from editor.canvas import MAX_ZOOM, MIN_ZOOM, HexMapCanvas


def _create_sample_catalog(tmp_path: Path) -> Path:
    tiles_dir = tmp_path / "assets" / "tiles"
    tiles_dir.mkdir(parents=True, exist_ok=True)
    img = Image.new("RGBA", (32, 32), (0, 0, 0, 0))
    for y in range(6, 28):
        for x in range(8, 24):
            img.putpixel((x, y), (40, 170, 90, 220))
    img.save(tiles_dir / "tree.png")
    return tmp_path


def _build_four_layer_map() -> HexMap:
    hex_map = HexMap.create_default(width=8, height=8, hex_size=32.0, iso_y_scale=0.70)
    hex_map.set_tile(
        "ground",
        1,
        1,
        PlacedTile(tileset_id="terrain", tile_id="grass", anchor="center"),
    )
    hex_map.set_tile(
        "ground_decor",
        1,
        1,
        PlacedTile(tileset_id="decor", tile_id="flowers", anchor="center"),
    )
    hex_map.set_tile(
        "objects",
        2,
        2,
        PlacedTile(
            tileset_id="tree.png",
            tile_id="0",
            asset_kind="tile",
            asset_file="tree.png",
            tile_index=0,
            scale=1.3,
            anchor="bottom_center",
        ),
    )
    hex_map.set_tile(
        "overhead",
        2,
        1,
        PlacedTile(tileset_id="clouds", tile_id="cloud", anchor="center"),
    )

    decor_layer = hex_map.get_layer("ground_decor")
    overhead_layer = hex_map.get_layer("overhead")
    assert decor_layer is not None
    assert overhead_layer is not None
    decor_layer.opacity = 0.5
    overhead_layer.visible = False
    return hex_map


def test_canvas_integrated_and_renders_layers_and_rgba_sprite(
    qtbot: QtBot,
    tmp_path: Path,
    ui_pause: Callable[[int | None], None],
) -> None:
    window = EditorMainWindow()
    qtbot.addWidget(window)
    window.show()
    qtbot.waitExposed(window)

    assert isinstance(window.centralWidget(), HexMapCanvas)
    assert window.centralWidget() is window.canvas

    project_root = _create_sample_catalog(tmp_path)
    catalog = scan_asset_catalog(project_root)
    hex_map = _build_four_layer_map()

    window.canvas.set_catalog(catalog)
    window.canvas.set_map(hex_map)
    window.canvas.set_pan(180.0, 140.0)
    ui_pause()

    pixmap_before = window.canvas.grab()
    assert not pixmap_before.isNull()

    overhead_layer = hex_map.get_layer("overhead")
    assert overhead_layer is not None
    overhead_layer.visible = True
    window.canvas.update()
    ui_pause()
    pixmap_after = window.canvas.grab()
    assert not pixmap_after.isNull()
    assert pixmap_before.toImage() != pixmap_after.toImage()

    assert window.close() is True


def test_toggle_grid_shortcut_g_and_signal(
    qtbot: QtBot,
    ui_pause: Callable[[int | None], None],
) -> None:
    window = EditorMainWindow()
    qtbot.addWidget(window)
    window.show()
    qtbot.waitExposed(window)
    window.canvas.set_map(HexMap.create_default(width=6, height=6))
    window.canvas.set_pan(180.0, 140.0)
    window.canvas.setFocus()
    ui_pause()

    emitted: list[bool] = []
    window.canvas.grid_visibility_changed.connect(emitted.append)

    assert window.canvas.show_grid is True
    assert window.toggle_grid_action.isChecked() is True

    qtbot.keyClick(window.canvas, Qt.Key.Key_G)
    ui_pause()
    assert window.canvas.show_grid is False
    assert window.toggle_grid_action.isChecked() is False
    assert emitted == [False]

    qtbot.keyClick(window.canvas, Qt.Key.Key_G)
    ui_pause()
    assert window.canvas.show_grid is True
    assert window.toggle_grid_action.isChecked() is True
    assert emitted == [False, True]

    assert window.close() is True


def test_wheel_zoom_updates_camera_and_respects_bounds(
    qtbot: QtBot,
    ui_pause: Callable[[int | None], None],
) -> None:
    window = EditorMainWindow()
    qtbot.addWidget(window)
    window.show()
    qtbot.waitExposed(window)
    window.canvas.set_map(HexMap.create_default(width=6, height=6))
    window.canvas.set_pan(180.0, 140.0)
    ui_pause()

    camera_events: list[tuple[float, float, float]] = []
    window.canvas.camera_changed.connect(
        lambda z, px, py: camera_events.append((z, px, py))
    )

    center = QPointF(window.canvas.width() / 2.0, window.canvas.height() / 2.0)
    global_pos = window.canvas.mapToGlobal(center.toPoint())

    wheel_in = QWheelEvent(
        center,
        QPointF(global_pos),
        QPoint(0, 0),
        QPoint(0, 120),
        Qt.MouseButton.NoButton,
        Qt.KeyboardModifier.NoModifier,
        Qt.ScrollPhase.NoScrollPhase,
        False,
    )
    QApplication.sendEvent(window.canvas, wheel_in)
    ui_pause()

    assert window.canvas.zoom > 1.0
    assert len(camera_events) == 1

    for _ in range(40):
        QApplication.sendEvent(window.canvas, wheel_in)
    assert MIN_ZOOM <= window.canvas.zoom <= MAX_ZOOM

    wheel_out = QWheelEvent(
        center,
        QPointF(global_pos),
        QPoint(0, 0),
        QPoint(0, -120),
        Qt.MouseButton.NoButton,
        Qt.KeyboardModifier.NoModifier,
        Qt.ScrollPhase.NoScrollPhase,
        False,
    )
    for _ in range(80):
        QApplication.sendEvent(window.canvas, wheel_out)
    assert MIN_ZOOM <= window.canvas.zoom <= MAX_ZOOM

    assert window.close() is True


def test_middle_button_pan_updates_camera_and_screen_to_hex(
    qtbot: QtBot,
    ui_pause: Callable[[int | None], None],
) -> None:
    window = EditorMainWindow()
    qtbot.addWidget(window)
    window.show()
    qtbot.waitExposed(window)
    window.canvas.set_map(HexMap.create_default(width=10, height=10))
    window.canvas.set_pan(200.0, 200.0)
    ui_pause()

    probe = QPoint(260, 220)
    hex_before = window.canvas.screen_to_hex(float(probe.x()), float(probe.y()))
    pan_before = (window.canvas.pan_x, window.canvas.pan_y)

    start = QPoint(200, 200)
    end = QPoint(320, 270)
    qtbot.mousePress(window.canvas, Qt.MouseButton.MiddleButton, pos=start)
    move_event = QMouseEvent(
        QMouseEvent.Type.MouseMove,
        QPointF(end),
        QPointF(window.canvas.mapToGlobal(end)),
        Qt.MouseButton.NoButton,
        Qt.MouseButton.MiddleButton,
        Qt.KeyboardModifier.NoModifier,
    )
    QApplication.sendEvent(window.canvas, move_event)
    qtbot.mouseRelease(window.canvas, Qt.MouseButton.MiddleButton, pos=end)
    ui_pause()

    assert window.canvas.pan_x == pan_before[0] + 120.0
    assert window.canvas.pan_y == pan_before[1] + 70.0
    hex_after = window.canvas.screen_to_hex(float(probe.x()), float(probe.y()))
    assert hex_after != hex_before

    assert window.close() is True


def test_hover_and_click_emit_expected_hex_signals(
    qtbot: QtBot,
    ui_pause: Callable[[int | None], None],
) -> None:
    window = EditorMainWindow()
    qtbot.addWidget(window)
    window.show()
    qtbot.waitExposed(window)
    window.canvas.set_map(HexMap.create_default(width=8, height=8))
    window.canvas.set_pan(200.0, 180.0)
    ui_pause()

    hovered: list[object] = []
    clicked: list[tuple[int, int, int]] = []
    window.canvas.hovered_hex_changed.connect(hovered.append)
    window.canvas.hex_clicked.connect(lambda q, r, btn: clicked.append((q, r, btn)))

    target_screen = window.canvas.hex_to_screen(2, 1).toPoint()
    hover_event = QMouseEvent(
        QMouseEvent.Type.MouseMove,
        QPointF(target_screen),
        QPointF(window.canvas.mapToGlobal(target_screen)),
        Qt.MouseButton.NoButton,
        Qt.MouseButton.NoButton,
        Qt.KeyboardModifier.NoModifier,
    )
    QApplication.sendEvent(window.canvas, hover_event)
    ui_pause()
    assert hovered
    assert hovered[-1] == (2, 1)

    qtbot.mouseClick(window.canvas, Qt.MouseButton.LeftButton, pos=target_screen)
    ui_pause()
    assert clicked == [(2, 1, int(Qt.MouseButton.LeftButton.value))]

    assert window.close() is True


def test_canvas_end_to_end_real_ui_workflow(
    qtbot: QtBot,
    tmp_path: Path,
    ui_pause: Callable[[int | None], None],
) -> None:
    """Fluxo completo de UI real: janela, mapa 4 camadas, tecla G, zoom, pan, clique e fechar."""
    window = EditorMainWindow()
    qtbot.addWidget(window)
    window.show()
    qtbot.waitExposed(window)

    project_root = _create_sample_catalog(tmp_path)
    catalog = scan_asset_catalog(project_root)
    hex_map = _build_four_layer_map()
    overhead_layer = hex_map.get_layer("overhead")
    assert overhead_layer is not None
    overhead_layer.visible = True

    window.canvas.set_catalog(catalog)
    window.canvas.set_map(hex_map)
    window.canvas.set_pan(200.0, 160.0)
    window.canvas.setFocus()
    ui_pause()

    # Valida mapa com 4 camadas padrão e objeto scale=1.3 / anchor="bottom_center"
    assert [layer.id for layer in hex_map.layers] == [
        "ground",
        "ground_decor",
        "objects",
        "overhead",
    ]
    obj_tile = hex_map.get_tile("objects", 2, 2)
    assert obj_tile is not None
    assert obj_tile.scale == 1.3
    assert obj_tile.anchor == "bottom_center"

    # 1. Tecla real G liga/desliga grade
    assert window.canvas.show_grid is True
    qtbot.keyClick(window.canvas, Qt.Key.Key_G)
    ui_pause()
    assert window.canvas.show_grid is False
    qtbot.keyClick(window.canvas, Qt.Key.Key_G)
    ui_pause()
    assert window.canvas.show_grid is True

    # 2. Zoom real com QWheelEvent na posição do mouse
    zoom_before = window.canvas.zoom
    mouse_pos = QPointF(window.canvas.width() / 2.0, window.canvas.height() / 2.0)
    wheel_in = QWheelEvent(
        mouse_pos,
        QPointF(window.canvas.mapToGlobal(mouse_pos.toPoint())),
        QPoint(0, 0),
        QPoint(0, 120),
        Qt.MouseButton.NoButton,
        Qt.KeyboardModifier.NoModifier,
        Qt.ScrollPhase.NoScrollPhase,
        False,
    )
    QApplication.sendEvent(window.canvas, wheel_in)
    ui_pause()
    assert window.canvas.zoom > zoom_before
    assert MIN_ZOOM <= window.canvas.zoom <= MAX_ZOOM

    # 3. Pan real com botão do meio (press/drag/release)
    pan_before = (window.canvas.pan_x, window.canvas.pan_y)
    drag_start = QPoint(240, 200)
    drag_end = QPoint(320, 250)
    qtbot.mousePress(window.canvas, Qt.MouseButton.MiddleButton, pos=drag_start)
    move_event = QMouseEvent(
        QMouseEvent.Type.MouseMove,
        QPointF(drag_end),
        QPointF(window.canvas.mapToGlobal(drag_end)),
        Qt.MouseButton.NoButton,
        Qt.MouseButton.MiddleButton,
        Qt.KeyboardModifier.NoModifier,
    )
    QApplication.sendEvent(window.canvas, move_event)
    qtbot.mouseRelease(window.canvas, Qt.MouseButton.MiddleButton, pos=drag_end)
    ui_pause()
    assert window.canvas.pan_x == pan_before[0] + 80.0
    assert window.canvas.pan_y == pan_before[1] + 50.0

    # 4. Clique esquerdo real em uma célula conhecida (q=2, r=2)
    clicked: list[tuple[int, int, int]] = []
    window.canvas.hex_clicked.connect(lambda q, r, btn: clicked.append((q, r, btn)))
    target_pos = window.canvas.hex_to_screen(2, 2).toPoint()
    qtbot.mouseClick(window.canvas, Qt.MouseButton.LeftButton, pos=target_pos)
    ui_pause()
    assert window.canvas.screen_to_hex(float(target_pos.x()), float(target_pos.y())) == (
        2,
        2,
    )
    assert clicked == [(2, 2, int(Qt.MouseButton.LeftButton.value))]

    # 5. Fechamento limpo
    assert window.close() is True
