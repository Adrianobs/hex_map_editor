"""Janela principal do hex_map_editor."""

from __future__ import annotations

import sys

from PySide6.QtCore import Qt
from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtWidgets import (
    QApplication,
    QDockWidget,
    QLabel,
    QMainWindow,
    QToolBar,
    QVBoxLayout,
    QWidget,
)

from editor.canvas import HexMapCanvas


class EditorMainWindow(QMainWindow):
    """Janela principal do editor de mapas hexagonais levemente isométricos."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("hex_map_editor")
        self.resize(1280, 720)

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
        self.setCentralWidget(self.canvas)

        self.toggle_grid_action = QAction("Grade (G)", self)
        self.toggle_grid_action.setObjectName("toggle_grid_action")
        self.toggle_grid_action.setCheckable(True)
        self.toggle_grid_action.setChecked(self.canvas.show_grid)
        self.toggle_grid_action.setShortcut(QKeySequence("G"))
        self.toggle_grid_action.toggled.connect(self.canvas.set_show_grid)
        self.canvas.grid_visibility_changed.connect(self.toggle_grid_action.setChecked)
        self.toolbar.addAction(self.toggle_grid_action)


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
