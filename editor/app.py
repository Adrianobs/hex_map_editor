"""Janela principal mínima do hex_map_editor (bootstrap)."""

from __future__ import annotations

import sys

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QApplication,
    QDockWidget,
    QLabel,
    QMainWindow,
    QToolBar,
    QVBoxLayout,
    QWidget,
)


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

        canvas_placeholder = QLabel("Canvas hexagonal (em breve)", self)
        canvas_placeholder.setAlignment(Qt.AlignmentFlag.AlignCenter)
        canvas_placeholder.setObjectName("canvas_placeholder")
        self.setCentralWidget(canvas_placeholder)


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
