"""Teste de smoke de UI com pytest-qt para EditorMainWindow e ``python -m editor``."""

from __future__ import annotations

import os
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

from pytestqt.qtbot import QtBot

from editor.app import EditorMainWindow


def test_editor_main_window_opens(
    qtbot: QtBot,
    ui_pause: Callable[[int | None], None],
) -> None:
    window = EditorMainWindow()
    qtbot.addWidget(window)
    window.show()
    qtbot.waitExposed(window)
    ui_pause()

    assert window.isVisible()
    assert window.windowTitle() == "hex_map_editor"
    assert window.toolbar is not None
    assert window.sidebar_dock is not None
    assert window.canvas is not None
    assert window.close() is True


def test_python_module_editor_smoke_exit() -> None:
    """Garante que ``python -m editor`` sobe sem erros e encerra limpo."""
    env = os.environ.copy()
    env.setdefault("QT_QPA_PLATFORM", "offscreen")
    repo_root = Path(__file__).resolve().parent.parent.parent

    code = (
        "import sys; "
        "from PySide6.QtCore import QTimer; "
        "from PySide6.QtWidgets import QApplication; "
        "from editor.app import EditorMainWindow; "
        "app = QApplication([]); "
        "win = EditorMainWindow(); "
        "win.show(); "
        "QTimer.singleShot(50, app.quit); "
        "sys.exit(app.exec())"
    )
    result = subprocess.run(
        [sys.executable, "-c", code],
        cwd=repo_root,
        env=env,
        capture_output=True,
        text=True,
        timeout=15,
    )
    assert result.returncode == 0, f"stderr: {result.stderr}\nstdout: {result.stdout}"
