"""Testes de interface real (pytest-qt) do Gerador de Assets Multi-Tema."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from pytestqt.qtbot import QtBot

from core.asset_catalog import TileSlice
from core.asset_generator import THEME_IDS
from editor.app import EditorMainWindow
from editor.asset_palette import TILE_SLICE_ROLE


def test_open_generator_dialog_and_preview_without_saving(
    qtbot: QtBot,
    tmp_path: Path,
) -> None:
    window = EditorMainWindow()
    qtbot.addWidget(window)
    window.set_assets_root(tmp_path)
    window.show()
    qtbot.waitExposed(window)

    assert window.asset_generator_action in window.toolbar.actions()
    assert window.asset_generator_action in window.assets_menu.actions()

    window.asset_generator_action.trigger()
    dialog = window.asset_generator_dialog
    assert dialog is not None
    qtbot.waitExposed(dialog)

    assert dialog.theme_combo.count() == len(THEME_IDS)
    assert dialog.environment_combo.count() == 2
    assert dialog.kind_combo.count() == 2

    qtbot.mouseClick(dialog.preview_button, Qt.MouseButton.LeftButton)
    pixmap = dialog.preview_label.pixmap()
    assert pixmap is not None
    assert not pixmap.isNull()
    assert not (tmp_path / "assets").exists()


def test_generate_and_save_tile_updates_palette_alphabetically(
    qtbot: QtBot,
    tmp_path: Path,
) -> None:
    window = EditorMainWindow()
    qtbot.addWidget(window)
    window.set_assets_root(tmp_path)
    window.show()
    qtbot.waitExposed(window)

    dialog = window.open_asset_generator_dialog()
    qtbot.waitExposed(dialog)

    # Seleciona Tile fixo / Spritesheet vertical, Steampunk, Interno
    tile_index = dialog.kind_combo.findData("tile")
    steampunk_index = dialog.theme_combo.findData("steampunk")
    interno_index = dialog.environment_combo.findData("interno")
    assert tile_index >= 0
    assert steampunk_index >= 0
    assert interno_index >= 0

    dialog.kind_combo.setCurrentIndex(tile_index)
    dialog.theme_combo.setCurrentIndex(steampunk_index)
    dialog.environment_combo.setCurrentIndex(interno_index)
    dialog.cols_spin.setValue(2)
    dialog.rows_spin.setValue(2)
    dialog.seed_spin.setValue(101)
    dialog.filename_edit.setText("z_engrenagens.png")

    qtbot.mouseClick(dialog.generate_button, Qt.MouseButton.LeftButton)

    saved_path = tmp_path / "assets" / "tiles" / "z_engrenagens.png"
    assert saved_path.is_file()
    assert window.asset_palette.tab_widget.currentIndex() == 1

    # Gera um segundo tile com nome alfabeticamente anterior
    dialog.filename_edit.setText("a_caldeira.png")
    qtbot.mouseClick(dialog.generate_button, Qt.MouseButton.LeftButton)

    second_path = tmp_path / "assets" / "tiles" / "a_caldeira.png"
    assert second_path.is_file()

    tiles_list = window.asset_palette.tiles_list
    discovered_files: list[str] = []
    for row in range(tiles_list.count()):
        item = tiles_list.item(row)
        tile_slice = item.data(TILE_SLICE_ROLE)
        assert isinstance(tile_slice, TileSlice)
        if not discovered_files or discovered_files[-1] != tile_slice.asset_file:
            discovered_files.append(tile_slice.asset_file)

    assert discovered_files == ["a_caldeira.png", "z_engrenagens.png"]


def test_generate_and_save_autotile_updates_autotiles_tab(
    qtbot: QtBot,
    tmp_path: Path,
) -> None:
    window = EditorMainWindow()
    qtbot.addWidget(window)
    window.set_assets_root(tmp_path)
    window.show()
    qtbot.waitExposed(window)

    dialog = window.open_asset_generator_dialog()
    qtbot.waitExposed(dialog)

    autotile_index = dialog.kind_combo.findData("autotile")
    medieval_index = dialog.theme_combo.findData("medieval")
    externo_index = dialog.environment_combo.findData("externo")
    dialog.kind_combo.setCurrentIndex(autotile_index)
    dialog.theme_combo.setCurrentIndex(medieval_index)
    dialog.environment_combo.setCurrentIndex(externo_index)
    dialog.filename_edit.setText("grama_medieval")

    qtbot.mouseClick(dialog.generate_button, Qt.MouseButton.LeftButton)

    saved_path = tmp_path / "assets" / "autotiles" / "grama_medieval.png"
    assert saved_path.is_file()
    assert window.asset_palette.tab_widget.currentIndex() == 0
    assert window.asset_palette.autotiles_list.count() == 64
