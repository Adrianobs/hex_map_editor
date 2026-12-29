"""Janela principal do hex_map_editor."""

from __future__ import annotations

import sys
from dataclasses import replace
from typing import Literal

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QAction, QActionGroup, QKeyEvent, QKeySequence
from PySide6.QtWidgets import (
    QApplication,
    QDockWidget,
    QLabel,
    QMainWindow,
    QToolBar,
    QVBoxLayout,
    QWidget,
)

from core.autotile import is_autotile, update_cell_and_neighbors
from core.flood_fill import flood_fill_layer
from core.history import UndoRedoStack
from core.map_model import HexMap, MapLayer, PlacedTile
from editor.canvas import HexMapCanvas

ToolType = Literal["brush", "eraser", "eyedropper", "bucket"]


def _default_tile_template() -> PlacedTile:
    return PlacedTile(
        tileset_id="default",
        tile_id="0",
        asset_kind="tile",
        asset_file="default.png",
        tile_index=0,
        anchor="center",
    )


def _tiles_equivalent_for_paint(a: PlacedTile | None, b: PlacedTile) -> bool:
    if a is None:
        return False
    if is_autotile(a) and is_autotile(b):
        return (
            a.tileset_id == b.tileset_id
            and a.tile_id == b.tile_id
            and a.asset_kind == b.asset_kind
            and a.asset_file == b.asset_file
            and a.tile_index == b.tile_index
            and a.scale == b.scale
            and a.offset_x == b.offset_x
            and a.offset_y == b.offset_y
            and a.anchor == b.anchor
        )
    return a == b


class EditorMainWindow(QMainWindow):
    """Janela principal do editor de mapas hexagonais levemente isométricos."""

    active_tool_changed = Signal(str)
    active_tile_changed = Signal(object)
    history_changed = Signal(bool, bool)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("hex_map_editor")
        self.resize(1280, 720)

        self._map_data: HexMap = HexMap.create_default()
        self.history: UndoRedoStack = UndoRedoStack(self._map_data)
        self._active_tool: ToolType = "brush"
        self._active_layer_id: str = "ground"
        self._active_tile_template: PlacedTile = _default_tile_template()
        self._is_stroking: bool = False

        self.toolbar = QToolBar("Ferramentas", self)
        self.toolbar.setObjectName("main_toolbar")
        self.addToolBar(Qt.ToolBarArea.TopToolBarArea, self.toolbar)

        self.sidebar_dock = QDockWidget("Painel Lateral", self)
        self.sidebar_dock.setObjectName("sidebar_dock")
        self.sidebar_dock.setAllowedAreas(Qt.DockWidgetArea.LeftDockWidgetArea)
        sidebar_content = QWidget(self.sidebar_dock)
        sidebar_layout = QVBoxLayout(sidebar_content)
        sidebar_layout.addWidget(QLabel("Paleta Unificada (em breve)"))
        sidebar_layout.addWidget(QLabel("Camadas (em breve)"))
        sidebar_layout.addWidget(QLabel("Minimapa (em breve)"))
        sidebar_layout.addStretch(1)
        self.sidebar_dock.setWidget(sidebar_content)
        self.addDockWidget(Qt.DockWidgetArea.LeftDockWidgetArea, self.sidebar_dock)

        self.canvas = HexMapCanvas(self)
        self.canvas.set_map(self._map_data)
        self.setCentralWidget(self.canvas)

        self.tool_action_group = QActionGroup(self)
        self.tool_action_group.setExclusive(True)

        self.brush_action = QAction("Pincel (B)", self)
        self.brush_action.setObjectName("brush_action")
        self.brush_action.setToolTip("Pincel (B)")
        self.brush_action.setCheckable(True)
        self.brush_action.setChecked(True)
        self.brush_action.setShortcut(QKeySequence("B"))
        self.brush_action.setShortcutContext(Qt.ShortcutContext.WindowShortcut)
        self.brush_action.triggered.connect(lambda: self.set_active_tool("brush"))
        self.tool_action_group.addAction(self.brush_action)
        self.toolbar.addAction(self.brush_action)

        self.eraser_action = QAction("Borracha (E)", self)
        self.eraser_action.setObjectName("eraser_action")
        self.eraser_action.setToolTip("Borracha (E)")
        self.eraser_action.setCheckable(True)
        self.eraser_action.setShortcut(QKeySequence("E"))
        self.eraser_action.setShortcutContext(Qt.ShortcutContext.WindowShortcut)
        self.eraser_action.triggered.connect(lambda: self.set_active_tool("eraser"))
        self.tool_action_group.addAction(self.eraser_action)
        self.toolbar.addAction(self.eraser_action)

        self.eyedropper_action = QAction("Conta-gotas (I)", self)
        self.eyedropper_action.setObjectName("eyedropper_action")
        self.eyedropper_action.setToolTip("Conta-gotas (I ou Alt+Clique)")
        self.eyedropper_action.setCheckable(True)
        self.eyedropper_action.setShortcut(QKeySequence("I"))
        self.eyedropper_action.setShortcutContext(Qt.ShortcutContext.WindowShortcut)
        self.eyedropper_action.triggered.connect(
            lambda: self.set_active_tool("eyedropper")
        )
        self.tool_action_group.addAction(self.eyedropper_action)
        self.toolbar.addAction(self.eyedropper_action)

        self.bucket_action = QAction("Balde (F)", self)
        self.bucket_action.setObjectName("bucket_action")
        self.bucket_action.setToolTip("Balde / Flood Fill (F)")
        self.bucket_action.setCheckable(True)
        self.bucket_action.setShortcut(QKeySequence("F"))
        self.bucket_action.setShortcutContext(Qt.ShortcutContext.WindowShortcut)
        self.bucket_action.triggered.connect(lambda: self.set_active_tool("bucket"))
        self.tool_action_group.addAction(self.bucket_action)
        self.toolbar.addAction(self.bucket_action)

        self.toolbar.addSeparator()

        self.undo_action = QAction("Desfazer (Ctrl+Z)", self)
        self.undo_action.setObjectName("undo_action")
        self.undo_action.setToolTip("Desfazer (Ctrl+Z)")
        self.undo_action.setShortcut(QKeySequence("Ctrl+Z"))
        self.undo_action.setShortcutContext(Qt.ShortcutContext.WindowShortcut)
        self.undo_action.setEnabled(False)
        self.undo_action.triggered.connect(self.undo)
        self.toolbar.addAction(self.undo_action)

        self.redo_action = QAction("Refazer (Ctrl+Y)", self)
        self.redo_action.setObjectName("redo_action")
        self.redo_action.setToolTip("Refazer (Ctrl+Y)")
        self.redo_action.setShortcut(QKeySequence("Ctrl+Y"))
        self.redo_action.setShortcutContext(Qt.ShortcutContext.WindowShortcut)
        self.redo_action.setEnabled(False)
        self.redo_action.triggered.connect(self.redo)
        self.toolbar.addAction(self.redo_action)

        self.toolbar.addSeparator()

        self.toggle_grid_action = QAction("Grade (G)", self)
        self.toggle_grid_action.setObjectName("toggle_grid_action")
        self.toggle_grid_action.setCheckable(True)
        self.toggle_grid_action.setChecked(self.canvas.show_grid)
        self.toggle_grid_action.setShortcut(QKeySequence("G"))
        self.toggle_grid_action.toggled.connect(self.canvas.set_show_grid)
        self.canvas.grid_visibility_changed.connect(self.toggle_grid_action.setChecked)
        self.toolbar.addAction(self.toggle_grid_action)

        self.canvas.hex_pressed.connect(self._on_canvas_hex_pressed)
        self.canvas.hex_moved.connect(self._on_canvas_hex_moved)
        self.canvas.hex_released.connect(self._on_canvas_hex_released)
        self.canvas.alt_hex_pressed.connect(self.pick_tile_at)
        self.canvas.focus_lost.connect(self._on_canvas_focus_lost)

    @property
    def map_data(self) -> HexMap:
        return self._map_data

    @property
    def active_tool(self) -> ToolType:
        return self._active_tool

    @property
    def active_layer_id(self) -> str:
        return self._active_layer_id

    @property
    def active_tile_template(self) -> PlacedTile:
        return replace(self._active_tile_template)

    def set_map(self, map_data: HexMap) -> None:
        """Define o mapa ativo, limpa o histórico e sincroniza o canvas."""
        self._cancel_active_stroke()
        self._map_data = map_data
        self.canvas.set_map(map_data)
        self.history.set_target(map_data)
        self.history.clear()
        if map_data.get_layer(self._active_layer_id) is None and map_data.layers:
            self._active_layer_id = map_data.layers[0].id
        self._sync_history_actions()

    def set_active_layer(self, layer_id: str) -> None:
        """Seleciona a camada ativa para edição."""
        if self._map_data.get_layer(layer_id) is None:
            raise KeyError(f"Camada não encontrada: {layer_id!r}.")
        self._cancel_active_stroke()
        self._active_layer_id = layer_id

    def set_active_tile_template(self, tile: PlacedTile) -> None:
        """Define o template de tile/autotile usado pela ferramenta Pincel."""
        self._active_tile_template = replace(tile)
        self.active_tile_changed.emit(replace(self._active_tile_template))

    def set_active_tool(self, tool: ToolType) -> None:
        """Seleciona a ferramenta ativa e sincroniza os botões da toolbar."""
        if tool not in ("brush", "eraser", "eyedropper", "bucket"):
            raise ValueError(f"Ferramenta inválida: {tool!r}.")
        self._cancel_active_stroke()
        self._active_tool = tool
        action_map = {
            "brush": self.brush_action,
            "eraser": self.eraser_action,
            "eyedropper": self.eyedropper_action,
            "bucket": self.bucket_action,
        }
        target_action = action_map[tool]
        if not target_action.isChecked():
            target_action.setChecked(True)
        self.active_tool_changed.emit(tool)

    def undo(self) -> bool:
        """Desfaz a última operação no histórico e atualiza o canvas."""
        self._cancel_active_stroke()
        if not self.history.undo():
            return False
        self._sync_history_actions()
        self.canvas.update()
        return True

    def redo(self) -> bool:
        """Refaz a última operação desfeita e atualiza o canvas."""
        self._cancel_active_stroke()
        if not self.history.redo():
            return False
        self._sync_history_actions()
        self.canvas.update()
        return True

    def pick_tile_at(self, q: int, r: int) -> PlacedTile | None:
        """Captura o tile/autotile em ``(q, r)`` para o pincel ativo (Conta-gotas).

        Busca primeiro na camada ativa; se estiver vazia em ``(q, r)``, busca na
        camada visível de maior ``z_index`` que possua conteúdo.
        """
        picked: PlacedTile | None = None
        active_layer = self._map_data.get_layer(self._active_layer_id)
        if active_layer is not None:
            picked = active_layer.tiles.get((q, r))

        if picked is None:
            ordered_top_down = sorted(
                self._map_data.layers,
                key=lambda layer: layer.z_index,
                reverse=True,
            )
            for layer in ordered_top_down:
                if not layer.visible:
                    continue
                candidate = layer.tiles.get((q, r))
                if candidate is not None:
                    picked = candidate
                    break

        if picked is None:
            return None

        template = replace(picked, autotile_mask=None)
        self.set_active_tile_template(template)
        return replace(template)

    def _sync_history_actions(self) -> None:
        can_undo = self.history.can_undo
        can_redo = self.history.can_redo
        self.undo_action.setEnabled(can_undo)
        self.redo_action.setEnabled(can_redo)
        self.history_changed.emit(can_undo, can_redo)

    def _cancel_active_stroke(self) -> None:
        if self._is_stroking:
            self._is_stroking = False
            self.history.cancel_transaction()

    def _active_editable_layer(self) -> MapLayer | None:
        layer = self._map_data.get_layer(self._active_layer_id)
        if layer is None or layer.locked:
            return None
        return layer

    def _apply_brush_at(self, layer: MapLayer, q: int, r: int) -> None:
        before = layer.tiles.get((q, r))
        new_tile = replace(self._active_tile_template)
        if _tiles_equivalent_for_paint(before, new_tile):
            return
        layer.tiles[(q, r)] = new_tile
        update_cell_and_neighbors(layer, q, r)
        self.history.record_tile_change(layer, q, r, before, layer.tiles[(q, r)])
        self.canvas.update()

    def _apply_eraser_at(self, layer: MapLayer, q: int, r: int) -> None:
        before = layer.tiles.get((q, r))
        if before is None:
            return
        layer.tiles.pop((q, r), None)
        update_cell_and_neighbors(layer, q, r)
        self.history.record_tile_change(layer, q, r, before, None)
        self.canvas.update()

    def _on_canvas_hex_pressed(self, q: int, r: int, button: int) -> None:
        if button != int(Qt.MouseButton.LeftButton.value):
            return
        if self._active_tool == "eyedropper":
            self.pick_tile_at(q, r)
            return

        layer = self._active_editable_layer()
        if layer is None:
            return

        if self._active_tool == "bucket":
            result = flood_fill_layer(
                self._map_data,
                layer,
                q,
                r,
                self._active_tile_template,
                history=self.history,
            )
            if result.changed:
                self._sync_history_actions()
                self.canvas.update()
            return

        label = "Pintar tiles" if self._active_tool == "brush" else "Apagar tiles"
        self.history.begin_transaction(label, layer=layer)
        self._is_stroking = True
        if self._active_tool == "brush":
            self._apply_brush_at(layer, q, r)
        else:
            self._apply_eraser_at(layer, q, r)

    def _on_canvas_hex_moved(self, q: int, r: int, buttons: int) -> None:
        if not self._is_stroking:
            return
        if not (buttons & int(Qt.MouseButton.LeftButton.value)):
            return
        layer = self._active_editable_layer()
        if layer is None:
            self._cancel_active_stroke()
            return
        if self._active_tool == "brush":
            self._apply_brush_at(layer, q, r)
        elif self._active_tool == "eraser":
            self._apply_eraser_at(layer, q, r)

    def _on_canvas_hex_released(self, q: int, r: int, button: int) -> None:
        del q, r
        if not self._is_stroking or button != int(Qt.MouseButton.LeftButton.value):
            return
        self._is_stroking = False
        self.history.commit_transaction()
        self._sync_history_actions()
        self.canvas.update()

    def _on_canvas_focus_lost(self) -> None:
        self._cancel_active_stroke()

    def keyPressEvent(self, event: QKeyEvent) -> None:  # noqa: N802
        if event.isAutoRepeat():
            super().keyPressEvent(event)
            return
        mods = event.modifiers()
        key = event.key()
        if mods == Qt.KeyboardModifier.NoModifier:
            if key == Qt.Key.Key_B:
                self.set_active_tool("brush")
                event.accept()
                return
            if key == Qt.Key.Key_E:
                self.set_active_tool("eraser")
                event.accept()
                return
            if key == Qt.Key.Key_I:
                self.set_active_tool("eyedropper")
                event.accept()
                return
            if key == Qt.Key.Key_F:
                self.set_active_tool("bucket")
                event.accept()
                return
        elif mods == Qt.KeyboardModifier.ControlModifier:
            if key == Qt.Key.Key_Z:
                self.undo()
                event.accept()
                return
            if key == Qt.Key.Key_Y:
                self.redo()
                event.accept()
                return
        super().keyPressEvent(event)


def main(argv: list[str] | None = None) -> int:
    app = QApplication.instance()
    owns_app = app is None
    if app is None:
        app = QApplication([sys.argv[0], *(argv or [])])

    window = EditorMainWindow()
    window.show()

    if owns_app:
        return app.exec()
    return 0
