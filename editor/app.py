"""Janela principal do hex_map_editor."""

from __future__ import annotations

import sys
from dataclasses import replace
from pathlib import Path
from typing import Literal

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QAction, QActionGroup, QKeyEvent, QKeySequence, QResizeEvent
from PySide6.QtWidgets import (
    QApplication,
    QDockWidget,
    QMainWindow,
    QSplitter,
    QToolBar,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from core.asset_catalog import AssetCatalog, TileSlice, scan_asset_catalog
from core.autotile import is_autotile, update_cell_and_neighbors
from core.clipboard import TileClipboard
from core.flood_fill import flood_fill_layer
from core.history import UndoRedoStack
from core.map_model import HexMap, MapLayer, PlacedTile
from core.project_model import Project
from core.transform import apply_tile_transform, reset_tile_transform
from editor.asset_generator_dialog import AssetGeneratorDialog
from editor.asset_palette import AssetPaletteWidget
from editor.canvas import HexMapCanvas
from editor.export_dialog import ExportDialog
from editor.layers_panel import LayersPanel
from editor.map_tree_panel import MapTreePanel
from editor.minimap import MinimapWidget, compute_pan_for_world_center
from editor.transform_inspector import ElementTransformInspector

ToolType = Literal["brush", "eraser", "eyedropper", "bucket", "select"]


class CollapsibleSection(QWidget):
    """Seção colapsável com cabeçalho clicável para a barra lateral esquerda."""

    toggled = Signal(bool)

    def __init__(
        self,
        title: str,
        content: QWidget,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName(f"section_{title.lower()}")
        self.content_widget = content

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(2)

        self.header_button = QToolButton(self)
        self.header_button.setObjectName(f"section_toggle_{title.lower()}")
        self.header_button.setText(title)
        self.header_button.setCheckable(True)
        self.header_button.setChecked(True)
        self.header_button.setToolButtonStyle(
            Qt.ToolButtonStyle.ToolButtonTextBesideIcon
        )
        self.header_button.setArrowType(Qt.ArrowType.DownArrow)
        self.header_button.setSizePolicy(
            self.header_button.sizePolicy().horizontalPolicy(),
            self.header_button.sizePolicy().verticalPolicy(),
        )
        self.header_button.toggled.connect(self._on_toggled)
        layout.addWidget(self.header_button)

        content.setParent(self)
        layout.addWidget(content, 1)

    @property
    def is_expanded(self) -> bool:
        return self.header_button.isChecked()

    def set_expanded(self, expanded: bool) -> None:
        self.header_button.setChecked(bool(expanded))

    def _on_toggled(self, expanded: bool) -> None:
        self.header_button.setArrowType(
            Qt.ArrowType.DownArrow if expanded else Qt.ArrowType.RightArrow
        )
        self.content_widget.setVisible(expanded)
        self.toggled.emit(expanded)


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
    selected_element_changed = Signal(object)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("hex_map_editor")
        self.resize(1280, 720)

        self._map_data: HexMap = HexMap.create_default(name="Mapa 001")
        self.project: Project = Project.create_default(
            "Novo Projeto",
            initial_map_name="Mapa 001",
            initial_map_id="map_001",
        )
        self._active_map_id: str = "map_001"
        self._maps_by_id: dict[str, HexMap] = {self._active_map_id: self._map_data}
        self.history: UndoRedoStack = UndoRedoStack(self._map_data)
        self.clipboard: TileClipboard = TileClipboard()
        self._paste_preview_active: bool = False
        self._active_tool: ToolType = "brush"
        self._active_layer_id: str = "ground"
        self._active_tile_template: PlacedTile = _default_tile_template()
        self._is_stroking: bool = False
        self._selected_element: tuple[str, tuple[int, int]] | None = None
        self._is_transforming: bool = False
        self._assets_root: Path = Path.cwd()
        self._asset_catalog: AssetCatalog = scan_asset_catalog(self._assets_root)
        self.asset_generator_dialog: AssetGeneratorDialog | None = None
        self.export_dialog: ExportDialog | None = None

        self.file_menu = self.menuBar().addMenu("Arquivo")
        self.file_menu.setObjectName("file_menu")

        self.assets_menu = self.menuBar().addMenu("Assets")
        self.assets_menu.setObjectName("assets_menu")

        self.toolbar = QToolBar("Ferramentas", self)
        self.toolbar.setObjectName("main_toolbar")
        self.addToolBar(Qt.ToolBarArea.TopToolBarArea, self.toolbar)

        self.sidebar_dock = QDockWidget("Painel Lateral", self)
        self.sidebar_dock.setObjectName("sidebar_dock")
        self.sidebar_dock.setAllowedAreas(Qt.DockWidgetArea.LeftDockWidgetArea)
        self.sidebar_dock.setMinimumWidth(140)
        sidebar_content = QWidget(self.sidebar_dock)
        sidebar_layout = QVBoxLayout(sidebar_content)
        sidebar_layout.setContentsMargins(4, 4, 4, 4)
        sidebar_layout.setSpacing(4)

        self.sidebar_splitter = QSplitter(Qt.Orientation.Vertical, sidebar_content)
        self.sidebar_splitter.setObjectName("sidebar_splitter")
        self.sidebar_splitter.setChildrenCollapsible(False)

        self.asset_palette = AssetPaletteWidget(sidebar_content)
        self.palette_panel = self.asset_palette
        self.asset_palette.set_catalog(self._asset_catalog)
        self.palette_section = CollapsibleSection(
            "Paleta", self.asset_palette, self.sidebar_splitter
        )
        self.sidebar_splitter.addWidget(self.palette_section)

        self.layers_panel = LayersPanel(sidebar_content)
        self.layers_panel.set_map(self._map_data, active_layer_id=self._active_layer_id)
        self.layers_section = CollapsibleSection(
            "Camadas", self.layers_panel, self.sidebar_splitter
        )
        self.sidebar_splitter.addWidget(self.layers_section)

        self.map_tree_panel = MapTreePanel(sidebar_content)
        self.map_tree_panel.set_project(
            self.project, active_map_id=self._active_map_id
        )
        self.map_tree_section = CollapsibleSection(
            "Mapas", self.map_tree_panel, self.sidebar_splitter
        )
        self.sidebar_splitter.addWidget(self.map_tree_section)

        self.minimap_widget = MinimapWidget(sidebar_content)
        self.minimap = self.minimap_widget
        self.minimap_widget.set_map(self._map_data)
        self.minimap_section = CollapsibleSection(
            "Minimapa", self.minimap_widget, self.sidebar_splitter
        )
        self.sidebar_splitter.addWidget(self.minimap_section)
        self.sidebar_splitter.setSizes([210, 170, 150, 140])

        sidebar_layout.addWidget(self.sidebar_splitter, 1)
        self.transform_inspector = ElementTransformInspector(sidebar_content)
        sidebar_layout.addWidget(self.transform_inspector)
        self.sidebar_dock.setWidget(sidebar_content)
        self.addDockWidget(Qt.DockWidgetArea.LeftDockWidgetArea, self.sidebar_dock)

        self.canvas = HexMapCanvas(self)
        self.canvas.set_map(self._map_data)
        self.canvas.set_catalog(self._asset_catalog)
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

        self.select_action = QAction("Selecionar (V)", self)
        self.select_action.setObjectName("select_action")
        self.select_action.setToolTip("Selecionar / Transformar elemento (V)")
        self.select_action.setCheckable(True)
        self.select_action.setShortcut(QKeySequence("V"))
        self.select_action.setShortcutContext(Qt.ShortcutContext.WindowShortcut)
        self.select_action.triggered.connect(lambda: self.set_active_tool("select"))
        self.tool_action_group.addAction(self.select_action)
        self.toolbar.addAction(self.select_action)

        self.toolbar.addSeparator()

        self.copy_action = QAction("Copiar (Ctrl+C)", self)
        self.copy_action.setObjectName("copy_action")
        self.copy_action.setToolTip("Copiar região selecionada (Ctrl+C)")
        self.copy_action.setShortcut(QKeySequence("Ctrl+C"))
        self.copy_action.setShortcutContext(Qt.ShortcutContext.WindowShortcut)
        self.copy_action.triggered.connect(self.copy_selected_region)
        self.toolbar.addAction(self.copy_action)

        self.paste_action = QAction("Colar (Ctrl+V)", self)
        self.paste_action.setObjectName("paste_action")
        self.paste_action.setToolTip("Colar região copiada (Ctrl+V)")
        self.paste_action.setShortcut(QKeySequence("Ctrl+V"))
        self.paste_action.setShortcutContext(Qt.ShortcutContext.WindowShortcut)
        self.paste_action.triggered.connect(self.paste_clipboard_region)
        self.toolbar.addAction(self.paste_action)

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
        self.toggle_grid_action.setToolTip("Alternar grade hexagonal (G)")
        self.toggle_grid_action.setCheckable(True)
        self.toggle_grid_action.setChecked(self.canvas.show_grid)
        self.toggle_grid_action.setShortcut(QKeySequence("G"))
        self.toggle_grid_action.setShortcutContext(Qt.ShortcutContext.WindowShortcut)
        self.toggle_grid_action.toggled.connect(self.canvas.set_show_grid)
        self.canvas.grid_visibility_changed.connect(self.toggle_grid_action.setChecked)
        self.toolbar.addAction(self.toggle_grid_action)

        self.toolbar.addSeparator()

        self.export_action = QAction("Exportar...", self)
        self.export_action.setObjectName("export_action")
        self.export_action.setToolTip("Exportar mapa para JSON ou PNG (Ctrl+E)")
        self.export_action.setShortcut(QKeySequence("Ctrl+E"))
        self.export_action.setShortcutContext(Qt.ShortcutContext.WindowShortcut)
        self.export_action.triggered.connect(self.open_export_dialog)
        self.toolbar.addAction(self.export_action)
        self.file_menu.addAction(self.export_action)

        self.asset_generator_action = QAction("Gerar Asset...", self)
        self.asset_generator_action.setObjectName("asset_generator_action")
        self.asset_generator_action.setToolTip(
            "Abrir Gerador de Assets (Tiles e Autotiles Multi-Tema)"
        )
        self.asset_generator_action.triggered.connect(self.open_asset_generator_dialog)
        self.toolbar.addAction(self.asset_generator_action)
        self.assets_menu.addAction(self.asset_generator_action)

        self.canvas.hex_pressed.connect(self._on_canvas_hex_pressed)
        self.canvas.hex_moved.connect(self._on_canvas_hex_moved)
        self.canvas.hex_released.connect(self._on_canvas_hex_released)
        self.canvas.alt_hex_pressed.connect(self.pick_tile_at)
        self.canvas.focus_lost.connect(self._on_canvas_focus_lost)
        self.canvas.camera_changed.connect(self._sync_minimap_viewport)
        self.canvas.hovered_hex_changed.connect(self._on_canvas_hovered_hex_changed)
        self.canvas.escape_pressed.connect(self.clear_region_selection)

        self.asset_palette.asset_selected.connect(self._on_palette_asset_selected)
        self.asset_palette.reload_requested.connect(self.reload_asset_catalog)

        self.layers_panel.active_layer_changed.connect(self.set_active_layer)
        self.layers_panel.layers_changed.connect(self._on_layers_changed)
        self.layers_panel.layer_visibility_changed.connect(
            self._on_layers_changed
        )
        self.layers_panel.layer_lock_changed.connect(self._on_layers_changed)
        self.layers_panel.layer_opacity_changed.connect(self._on_layers_changed)

        self.map_tree_panel.map_created.connect(self._on_map_created)
        self.map_tree_panel.map_duplicated.connect(self._on_map_duplicated)
        self.map_tree_panel.map_removed.connect(self._on_map_removed)
        self.map_tree_panel.map_selected.connect(self.select_map)

        self.minimap_widget.world_center_requested.connect(
            self._on_minimap_world_center_requested
        )

        self.transform_inspector.transform_interaction_started.connect(
            self._on_transform_interaction_started
        )
        self.transform_inspector.transform_preview_requested.connect(
            self._on_transform_preview_requested
        )
        self.transform_inspector.transform_commit_requested.connect(
            self._on_transform_commit_requested
        )
        self.transform_inspector.reset_requested.connect(
            self._on_transform_reset_requested
        )
        self._sync_minimap_viewport()

    @property
    def map_data(self) -> HexMap:
        return self._map_data

    @property
    def active_map_id(self) -> str:
        return self._active_map_id

    @property
    def active_tool(self) -> ToolType:
        return self._active_tool

    @property
    def active_layer_id(self) -> str:
        return self._active_layer_id

    @property
    def active_tile_template(self) -> PlacedTile:
        return replace(self._active_tile_template)

    @property
    def selected_element(self) -> tuple[str, tuple[int, int]] | None:
        return self._selected_element

    @property
    def asset_catalog(self) -> AssetCatalog:
        return self._asset_catalog

    def set_assets_root(self, root: Path | str) -> AssetCatalog:
        """Define o diretório raiz de assets e recarrega o catálogo global."""
        self._assets_root = Path(root)
        if self.asset_generator_dialog is not None:
            self.asset_generator_dialog.set_assets_root(self._assets_root)
        return self.reload_asset_catalog()

    def set_asset_catalog(self, catalog: AssetCatalog) -> None:
        """Atualiza o catálogo global exibido na paleta lateral e no canvas."""
        self._asset_catalog = catalog
        self.asset_palette.set_catalog(catalog)
        self.canvas.set_catalog(catalog)

    def reload_asset_catalog(self) -> AssetCatalog:
        """Reexecuta a varredura de ``assets/`` e atualiza a paleta."""
        catalog = scan_asset_catalog(self._assets_root)
        self.set_asset_catalog(catalog)
        return catalog

    def open_export_dialog(self) -> ExportDialog:
        """Abre o diálogo de exportação conectado ao mapa ativo e catálogo atual."""
        if self.export_dialog is None:
            self.export_dialog = ExportDialog(
                self._map_data,
                self._asset_catalog,
                self,
            )
            self.export_dialog.export_completed.connect(self._on_export_completed)
        else:
            self.export_dialog.set_context(self._map_data, self._asset_catalog)
        self.export_dialog.show()
        self.export_dialog.raise_()
        self.export_dialog.activateWindow()
        return self.export_dialog

    def _on_export_completed(self, fmt: str, path_str: str) -> None:
        self.statusBar().showMessage(
            f"Mapa exportado ({fmt.upper()}) em {path_str}", 4000
        )

    def open_asset_generator_dialog(self) -> AssetGeneratorDialog:
        """Abre o diálogo do Gerador de Assets conectado ao catálogo atual."""
        if self.asset_generator_dialog is None:
            self.asset_generator_dialog = AssetGeneratorDialog(
                self._assets_root,
                self,
            )
            self.asset_generator_dialog.asset_generated.connect(
                self._on_asset_generated
            )
        else:
            self.asset_generator_dialog.set_assets_root(self._assets_root)
        self.asset_generator_dialog.show()
        self.asset_generator_dialog.raise_()
        self.asset_generator_dialog.activateWindow()
        return self.asset_generator_dialog

    def _on_asset_generated(self, asset_kind: str, path_str: str) -> None:
        self.reload_asset_catalog()
        self.asset_palette.refresh()
        tab_index = 0 if asset_kind == "autotile" else 1
        self.asset_palette.tab_widget.setCurrentIndex(tab_index)
        file_name = Path(path_str).name
        kind = "autotile" if asset_kind == "autotile" else "tile"
        self.asset_palette.select_asset(kind, file_name, 0, emit_signal=False)

    def set_map(self, map_data: HexMap) -> None:
        """Define o mapa ativo, limpa o histórico e sincroniza o canvas e painéis."""
        self._cancel_active_stroke()
        self.clear_element_selection()
        self._map_data = map_data
        self._maps_by_id[self._active_map_id] = map_data
        self.canvas.set_map(map_data)
        self.history.set_target(map_data)
        self.history.clear()
        if map_data.get_layer(self._active_layer_id) is None and map_data.layers:
            self._active_layer_id = map_data.layers[0].id
        self.layers_panel.set_map(map_data, active_layer_id=self._active_layer_id)
        self.minimap_widget.set_map(map_data)
        self._sync_minimap_viewport()
        self._sync_history_actions()

    def select_map(self, map_id: str) -> None:
        """Carrega o mapa identificado por ``map_id`` como mapa ativo do editor."""
        node = self.project.get_node(map_id)
        self._active_map_id = node.id
        target_map = self._maps_by_id.get(node.id)
        if target_map is None:
            target_map = HexMap.create_default(name=node.name)
            self._maps_by_id[node.id] = target_map
        else:
            target_map.name = node.name
        self.set_map(target_map)
        self.map_tree_panel.select_map(node.id, emit_signal=False)

    def set_active_layer(self, layer_id: str) -> None:
        """Seleciona a camada ativa para edição."""
        if self._map_data.get_layer(layer_id) is None:
            raise KeyError(f"Camada não encontrada: {layer_id!r}.")
        self._cancel_active_stroke()
        self.clear_element_selection()
        self._active_layer_id = layer_id
        self.layers_panel.set_active_layer(layer_id)

    def set_active_tile_template(self, tile: PlacedTile) -> None:
        """Define o template de tile/autotile usado pela ferramenta Pincel."""
        self._active_tile_template = replace(tile)
        self.active_tile_changed.emit(replace(self._active_tile_template))

    def set_active_tool(self, tool: ToolType) -> None:
        """Seleciona a ferramenta ativa e sincroniza os botões da toolbar."""
        if tool not in ("brush", "eraser", "eyedropper", "bucket", "select"):
            raise ValueError(f"Ferramenta inválida: {tool!r}.")
        self._cancel_active_stroke()
        self._active_tool = tool
        self.canvas.set_selection_mode(tool == "select")
        action_map = {
            "brush": self.brush_action,
            "eraser": self.eraser_action,
            "eyedropper": self.eyedropper_action,
            "bucket": self.bucket_action,
            "select": self.select_action,
        }
        target_action = action_map[tool]
        if not target_action.isChecked():
            target_action.setChecked(True)
        self.active_tool_changed.emit(tool)

    def undo(self) -> bool:
        """Desfaz a última operação no histórico e atualiza o canvas."""
        self._cancel_active_stroke()
        self._commit_transform_transaction()
        if not self.history.undo():
            return False
        self._sync_history_actions()
        self.refresh_transform_inspector()
        self.canvas.update()
        self.minimap_widget.refresh()
        return True

    def redo(self) -> bool:
        """Refaz a última operação desfeita e atualiza o canvas."""
        self._cancel_active_stroke()
        self._commit_transform_transaction()
        if not self.history.redo():
            return False
        self._sync_history_actions()
        self.refresh_transform_inspector()
        self.canvas.update()
        self.minimap_widget.refresh()
        return True

    def select_element_at(self, q: int, r: int) -> PlacedTile | None:
        """Seleciona o elemento em ``(q, r)`` na camada ativa para inspeção/transformação."""
        self._commit_transform_transaction()
        layer = self._map_data.get_layer(self._active_layer_id)
        if layer is None:
            self.clear_element_selection()
            return None
        coord = (int(q), int(r))
        tile = layer.tiles.get(coord)
        if tile is None:
            self.clear_element_selection()
            return None

        self._selected_element = (layer.id, coord)
        self.canvas.set_selected_hex(coord)
        self.transform_inspector.set_selection(
            layer_name=layer.name,
            coord=coord,
            tile=tile,
            locked=layer.locked,
        )
        self.selected_element_changed.emit(self._selected_element)
        return replace(tile)

    def clear_element_selection(self) -> None:
        """Limpa a seleção atual e oculta o inspetor de transformação."""
        self._commit_transform_transaction()
        had_selection = self._selected_element is not None
        self._selected_element = None
        self.canvas.set_selected_hex(None)
        self.transform_inspector.clear_selection()
        if had_selection:
            self.selected_element_changed.emit(None)

    def clear_region_selection(self) -> None:
        """Limpa a seleção de região, o preview de colagem e a seleção de elemento."""
        self._paste_preview_active = False
        self.canvas.clear_selected_region()
        self.canvas.clear_paste_preview()
        self.clear_element_selection()

    def copy_selected_region(self) -> int:
        """Copia os tiles da região selecionada na camada ativa para o clipboard."""
        layer = self._map_data.get_layer(self._active_layer_id)
        if layer is None:
            return 0
        coords = set(self.canvas.selected_region)
        if not coords and self._selected_element is not None:
            sel_layer_id, sel_coord = self._selected_element
            if sel_layer_id == self._active_layer_id:
                coords.add(sel_coord)
        if not coords:
            return 0
        copied = self.clipboard.copy_region(layer, coords)
        if copied > 0:
            self._paste_preview_active = True
            self._update_paste_preview()
            self.statusBar().showMessage(f"{copied} tile(s) copiado(s).", 2500)
        return copied

    def paste_clipboard_region(
        self,
        target: tuple[int, int] | None = None,
    ) -> bool:
        """Cola o conteúdo do clipboard na camada ativa em 1 operação no histórico."""
        if self.clipboard.is_empty:
            return False
        layer = self._map_data.get_layer(self._active_layer_id)
        if layer is None:
            return False
        if layer.locked:
            self.statusBar().showMessage(
                f"Camada '{layer.name}' está travada; colagem ignorada.", 3000
            )
            return False

        resolved_target = target
        if resolved_target is None:
            resolved_target = self.canvas.hovered_hex
        if resolved_target is None:
            resolved_target = self.canvas.selected_hex
        if resolved_target is None and self.canvas.selected_region:
            resolved_target = min(
                self.canvas.selected_region, key=lambda c: (c[1], c[0])
            )
        if resolved_target is None:
            resolved_target = (0, 0)

        self._cancel_active_stroke()
        self._commit_transform_transaction()
        prev_undo_count = self.history.undo_count
        self.clipboard.paste_region(
            self._map_data,
            self._active_layer_id,
            resolved_target,
            history=self.history,
        )
        changed = self.history.undo_count > prev_undo_count
        if changed:
            self._sync_history_actions()
            self.refresh_transform_inspector()
            self.canvas.update()
            self.minimap_widget.refresh()
        return changed

    def _update_paste_preview(self) -> None:
        if (
            not self._paste_preview_active
            or self.clipboard.is_empty
            or self.canvas.hovered_hex is None
        ):
            self.canvas.clear_paste_preview()
            return
        self.canvas.set_paste_preview(
            self.clipboard.preview_targets(self.canvas.hovered_hex)
        )

    def _on_canvas_hovered_hex_changed(self, _coord: object) -> None:
        self._update_paste_preview()

    def refresh_transform_inspector(self) -> None:
        """Ressincroniza o inspetor com o estado atual do elemento selecionado."""
        if self._selected_element is None:
            return
        layer_id, coord = self._selected_element
        layer = self._map_data.get_layer(layer_id)
        if layer is None or coord not in layer.tiles:
            self.clear_element_selection()
            return
        self.transform_inspector.set_selection(
            layer_name=layer.name,
            coord=coord,
            tile=layer.tiles[coord],
            locked=layer.locked,
        )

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
        self.asset_palette.select_asset(
            template.asset_kind,
            template.asset_file,
            template.tile_index,
        )
        return replace(template)

    def _on_palette_asset_selected(self, tile_slice: TileSlice) -> None:
        template = PlacedTile(
            tileset_id=tile_slice.asset_file,
            tile_id=str(tile_slice.tile_index),
            asset_kind=tile_slice.asset_kind,
            asset_file=tile_slice.asset_file,
            tile_index=tile_slice.tile_index,
            anchor=self._active_tile_template.anchor,
        )
        self.set_active_tile_template(template)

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

    def _on_layers_changed(self, *_args: object) -> None:
        if (
            self._map_data.get_layer(self._active_layer_id) is None
            and self._map_data.layers
        ):
            self._active_layer_id = self._map_data.layers[0].id
            self.layers_panel.set_active_layer(self._active_layer_id)
        self.refresh_transform_inspector()
        self.canvas.update()
        self.minimap_widget.refresh()

    def _on_map_created(self, map_id: str) -> None:
        node = self.project.get_node(map_id)
        if map_id not in self._maps_by_id:
            self._maps_by_id[map_id] = HexMap.create_default(name=node.name)

    def _on_map_duplicated(self, source_id: str, cloned_id: str) -> None:
        source_map = self._maps_by_id.get(source_id)
        cloned_node = self.project.get_node(cloned_id)
        if source_map is not None:
            cloned_map = HexMap.from_dict(source_map.to_dict())
            cloned_map.name = cloned_node.name
        else:
            cloned_map = HexMap.create_default(name=cloned_node.name)
        self._maps_by_id[cloned_id] = cloned_map

    def _on_map_removed(self, removed_ids: list[str]) -> None:
        for map_id in removed_ids:
            self._maps_by_id.pop(map_id, None)

    def _sync_minimap_viewport(self, *_args: object) -> None:
        canvas_w = max(1, self.canvas.width())
        canvas_h = max(1, self.canvas.height())
        wx0, wy0 = self.canvas.screen_to_world(0.0, 0.0)
        wx1, wy1 = self.canvas.screen_to_world(float(canvas_w), float(canvas_h))
        self.minimap_widget.set_viewport(
            (wx0, wy0, wx1, wy1),
            zoom=self.canvas.zoom,
            canvas_size=(canvas_w, canvas_h),
        )

    def _on_minimap_world_center_requested(self, wx: float, wy: float) -> None:
        canvas_w = max(1, self.canvas.width())
        canvas_h = max(1, self.canvas.height())
        pan_x, pan_y = compute_pan_for_world_center(
            wx,
            wy,
            float(canvas_w),
            float(canvas_h),
            self.canvas.zoom,
        )
        self.canvas.set_pan(pan_x, pan_y)

    def _apply_brush_at(self, layer: MapLayer, q: int, r: int) -> None:
        before = layer.tiles.get((q, r))
        new_tile = replace(self._active_tile_template)
        if _tiles_equivalent_for_paint(before, new_tile):
            return
        layer.tiles[(q, r)] = new_tile
        update_cell_and_neighbors(layer, q, r)
        self.history.record_tile_change(layer, q, r, before, layer.tiles[(q, r)])
        self.canvas.update()
        self.minimap_widget.refresh()

    def _apply_eraser_at(self, layer: MapLayer, q: int, r: int) -> None:
        before = layer.tiles.get((q, r))
        if before is None:
            return
        layer.tiles.pop((q, r), None)
        update_cell_and_neighbors(layer, q, r)
        self.history.record_tile_change(layer, q, r, before, None)
        self.canvas.update()
        self.minimap_widget.refresh()

    def _selected_layer_and_coord(self) -> tuple[MapLayer, tuple[int, int]] | None:
        if self._selected_element is None:
            return None
        layer_id, coord = self._selected_element
        layer = self._map_data.get_layer(layer_id)
        if layer is None or coord not in layer.tiles:
            return None
        return (layer, coord)

    def _begin_transform_transaction(self, layer: MapLayer) -> None:
        if self._is_transforming:
            return
        self.history.begin_transaction("Transformar elemento", layer=layer)
        self._is_transforming = True

    def _commit_transform_transaction(self) -> None:
        if not self._is_transforming:
            return
        self._is_transforming = False
        self.history.commit_transaction()
        self._sync_history_actions()

    def _on_transform_interaction_started(self) -> None:
        resolved = self._selected_layer_and_coord()
        if resolved is None:
            return
        layer, _ = resolved
        if layer.locked:
            return
        self._begin_transform_transaction(layer)

    def _on_transform_preview_requested(
        self,
        scale: float,
        offset_x: float,
        offset_y: float,
    ) -> None:
        resolved = self._selected_layer_and_coord()
        if resolved is None:
            return
        layer, coord = resolved
        if layer.locked:
            self.refresh_transform_inspector()
            return
        self._begin_transform_transaction(layer)
        apply_tile_transform(
            layer,
            coord,
            scale=scale,
            offset_x=offset_x,
            offset_y=offset_y,
            history=self.history,
        )
        self.canvas.update()

    def _on_transform_commit_requested(
        self,
        scale: float,
        offset_x: float,
        offset_y: float,
    ) -> None:
        resolved = self._selected_layer_and_coord()
        if resolved is None:
            self._commit_transform_transaction()
            return
        layer, coord = resolved
        if layer.locked:
            self._commit_transform_transaction()
            self.refresh_transform_inspector()
            return
        if not self._is_transforming:
            self._begin_transform_transaction(layer)
        apply_tile_transform(
            layer,
            coord,
            scale=scale,
            offset_x=offset_x,
            offset_y=offset_y,
            history=self.history,
        )
        self._commit_transform_transaction()
        self.canvas.update()

    def _on_transform_reset_requested(self) -> None:
        self._commit_transform_transaction()
        resolved = self._selected_layer_and_coord()
        if resolved is None:
            return
        layer, coord = resolved
        if layer.locked:
            self.refresh_transform_inspector()
            return
        command = reset_tile_transform(layer, coord, history=self.history)
        if command is not None:
            self._sync_history_actions()
            self.refresh_transform_inspector()
            self.canvas.update()

    def _on_canvas_hex_pressed(self, q: int, r: int, button: int) -> None:
        if button != int(Qt.MouseButton.LeftButton.value):
            return
        if self._active_tool == "select":
            self.select_element_at(q, r)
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
                self.minimap_widget.refresh()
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

    def resizeEvent(self, event: QResizeEvent) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._sync_minimap_viewport()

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
            if key == Qt.Key.Key_V:
                self.set_active_tool("select")
                event.accept()
                return
            if key == Qt.Key.Key_G:
                self.canvas.toggle_grid()
                event.accept()
                return
            if key == Qt.Key.Key_Escape:
                self.clear_region_selection()
                event.accept()
                return
        elif mods == Qt.KeyboardModifier.ControlModifier:
            if key == Qt.Key.Key_E:
                self.open_export_dialog()
                event.accept()
                return
            if key == Qt.Key.Key_C:
                self.copy_selected_region()
                event.accept()
                return
            if key == Qt.Key.Key_V:
                self.paste_clipboard_region()
                event.accept()
                return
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
