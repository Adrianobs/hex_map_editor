"""Testes reais de UI para a paleta lateral responsiva em abas (Autotiles / Tiles)."""

from __future__ import annotations

from pathlib import Path

from PIL import Image
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QListWidget

from core.asset_catalog import TileSlice
from core.map_model import PlacedTile
from editor.app import EditorMainWindow
from editor.asset_palette import TILE_SLICE_ROLE


def _save_solid_png(path: Path, rgba: tuple[int, int, int, int]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    img = Image.new("RGBA", (32, 32), rgba)
    img.save(path)


def _save_vertical_spritesheet(
    path: Path,
    colors_by_row: list[tuple[int, int, int, int]],
) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    width = 32
    height = 32 * len(colors_by_row)
    sheet = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    for row_index, color in enumerate(colors_by_row):
        tile = Image.new("RGBA", (32, 32), color)
        sheet.paste(tile, (0, row_index * 32))
    sheet.save(path)


def _build_sample_assets(root: Path) -> Path:
    autotiles_dir = root / "assets" / "autotiles"
    tiles_dir = root / "assets" / "tiles"

    # Criados propositalmente fora de ordem alfabética no disco
    _save_solid_png(autotiles_dir / "z_terra.png", (150, 90, 40, 255))
    _save_solid_png(autotiles_dir / "a_agua.png", (40, 120, 220, 255))
    _save_solid_png(autotiles_dir / "m_grama.png", (60, 180, 75, 255))

    _save_solid_png(tiles_dir / "z_prop.png", (200, 180, 50, 255))
    _save_vertical_spritesheet(
        tiles_dir / "b_sheet.png",
        [
            (220, 60, 60, 255),
            (0, 0, 0, 0),  # linha 100% transparente deve ser ignorada
            (60, 220, 180, 255),
            (180, 80, 220, 255),
            (90, 140, 240, 255),
        ],
    )
    _save_solid_png(tiles_dir / "a_pedra.png", (130, 130, 140, 255))
    return root


def _items_in_first_row(list_widget: QListWidget) -> int:
    if list_widget.count() == 0:
        return 0
    first_y = list_widget.visualItemRect(list_widget.item(0)).y()
    count = 0
    for idx in range(list_widget.count()):
        rect = list_widget.visualItemRect(list_widget.item(idx))
        if rect.y() == first_y:
            count += 1
        else:
            break
    return count


def test_palette_tabs_alphabetical_order_tooltips_and_vertical_only_scroll(
    qtbot,
    tmp_path: Path,
) -> None:
    _build_sample_assets(tmp_path)
    window = EditorMainWindow()
    qtbot.addWidget(window)
    window.set_assets_root(tmp_path)
    window.show()
    qtbot.waitExposed(window)

    palette = window.asset_palette
    assert palette.tab_widget.count() == 2
    assert palette.tab_widget.tabText(0) == "Autotiles"
    assert palette.tab_widget.tabText(1) == "Tiles"

    # Política de rolagem exclusivamente vertical em ambas as abas
    assert (
        palette.autotiles_list.horizontalScrollBarPolicy()
        == Qt.ScrollBarPolicy.ScrollBarAlwaysOff
    )
    assert (
        palette.tiles_list.horizontalScrollBarPolicy()
        == Qt.ScrollBarPolicy.ScrollBarAlwaysOff
    )

    autotile_slices = [
        palette.autotiles_list.item(i).data(TILE_SLICE_ROLE)
        for i in range(palette.autotiles_list.count())
    ]
    assert [s.asset_file for s in autotile_slices] == [
        "a_agua.png",
        "m_grama.png",
        "z_terra.png",
    ]

    tile_slices = [
        palette.tiles_list.item(i).data(TILE_SLICE_ROLE)
        for i in range(palette.tiles_list.count())
    ]
    assert [(s.asset_file, s.tile_index) for s in tile_slices] == [
        ("a_pedra.png", 0),
        ("b_sheet.png", 0),
        ("b_sheet.png", 2),
        ("b_sheet.png", 3),
        ("b_sheet.png", 4),
        ("z_prop.png", 0),
    ]

    for list_widget in (palette.autotiles_list, palette.tiles_list):
        for i in range(list_widget.count()):
            item = list_widget.item(i)
            tile_slice = item.data(TILE_SLICE_ROLE)
            assert isinstance(tile_slice, TileSlice)
            assert not item.icon().isNull()
            assert tile_slice.asset_file in item.toolTip()
            assert str(tile_slice.tile_index) in item.toolTip()


def test_palette_responsive_columns_on_sidebar_resize(
    qtbot,
    tmp_path: Path,
) -> None:
    _build_sample_assets(tmp_path)
    window = EditorMainWindow()
    qtbot.addWidget(window)
    window.set_assets_root(tmp_path)
    window.show()
    qtbot.waitExposed(window)

    palette = window.asset_palette
    palette.tab_widget.setCurrentIndex(1)  # Aba Tiles (6 itens)

    # Estreito
    window.resizeDocks([window.sidebar_dock], [150], Qt.Orientation.Horizontal)
    QApplication.processEvents()
    qtbot.wait(20)
    cols_narrow = _items_in_first_row(palette.tiles_list)

    # Largo
    window.resizeDocks([window.sidebar_dock], [440], Qt.Orientation.Horizontal)
    QApplication.processEvents()
    qtbot.wait(20)
    cols_wide = _items_in_first_row(palette.tiles_list)

    # Estreito novamente
    window.resizeDocks([window.sidebar_dock], [150], Qt.Orientation.Horizontal)
    QApplication.processEvents()
    qtbot.wait(20)
    cols_narrow_again = _items_in_first_row(palette.tiles_list)

    assert cols_narrow >= 1
    assert cols_wide > cols_narrow
    assert cols_narrow_again < cols_wide
    assert (
        palette.tiles_list.horizontalScrollBarPolicy()
        == Qt.ScrollBarPolicy.ScrollBarAlwaysOff
    )


def test_palette_click_updates_active_tile_and_syncs_with_eyedropper_and_reload(
    qtbot,
    tmp_path: Path,
) -> None:
    _build_sample_assets(tmp_path)
    window = EditorMainWindow()
    qtbot.addWidget(window)
    window.set_assets_root(tmp_path)
    window.show()
    qtbot.waitExposed(window)

    palette = window.asset_palette
    emitted: list[TileSlice] = []
    palette.asset_selected.connect(emitted.append)

    # Clique real em um item da aba Autotiles (m_grama.png, índice 1)
    palette.tab_widget.setCurrentIndex(0)
    QApplication.processEvents()
    autotile_item = palette.autotiles_list.item(1)
    autotile_rect = palette.autotiles_list.visualItemRect(autotile_item)
    qtbot.mouseClick(
        palette.autotiles_list.viewport(),
        Qt.MouseButton.LeftButton,
        pos=autotile_rect.center(),
    )

    assert len(emitted) == 1
    assert emitted[-1].asset_kind == "autotile"
    assert emitted[-1].asset_file == "m_grama.png"
    assert window.active_tile_template.asset_kind == "autotile"
    assert window.active_tile_template.asset_file == "m_grama.png"

    # Clique real em um item da aba Tiles (b_sheet.png #2, índice 2)
    palette.tab_widget.setCurrentIndex(1)
    QApplication.processEvents()
    tile_item = palette.tiles_list.item(2)
    tile_rect = palette.tiles_list.visualItemRect(tile_item)
    qtbot.mouseClick(
        palette.tiles_list.viewport(),
        Qt.MouseButton.LeftButton,
        pos=tile_rect.center(),
    )

    assert len(emitted) == 2
    assert emitted[-1].asset_kind == "tile"
    assert emitted[-1].asset_file == "b_sheet.png"
    assert emitted[-1].tile_index == 2
    assert window.active_tile_template.asset_kind == "tile"
    assert window.active_tile_template.asset_file == "b_sheet.png"
    assert window.active_tile_template.tile_index == 2
    # Seleção exclusiva: aba Autotiles limpa
    assert len(palette.autotiles_list.selectedItems()) == 0

    # Sincronização com Conta-gotas (pick_tile_at)
    ground_layer = window.map_data.get_layer("ground")
    assert ground_layer is not None
    ground_layer.tiles[(2, 2)] = PlacedTile(
        tileset_id="a_agua.png",
        tile_id="0",
        asset_kind="autotile",
        asset_file="a_agua.png",
        tile_index=0,
    )
    picked = window.pick_tile_at(2, 2)
    assert picked is not None
    assert palette.tab_widget.currentIndex() == 0
    selected = palette.selected_slice()
    assert selected is not None
    assert selected.asset_kind == "autotile"
    assert selected.asset_file == "a_agua.png"

    # Botão de recarregar catálogo
    _save_solid_png(tmp_path / "assets" / "tiles" / "c_novo.png", (10, 200, 200, 255))
    qtbot.mouseClick(palette.reload_button, Qt.MouseButton.LeftButton)
    reloaded_files = [
        palette.tiles_list.item(i).data(TILE_SLICE_ROLE).asset_file
        for i in range(palette.tiles_list.count())
    ]
    assert "c_novo.png" in reloaded_files
