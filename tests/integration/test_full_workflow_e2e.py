"""Teste de integração ponta a ponta (E2E) de toda a jornada do usuário.

Valida a integração contínua dos módulos 001–015 abrindo ``EditorMainWindow()``
real com ``pytest-qt``, sem mocks do alvo e sem chamar métodos privados.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtGui import QImage, QWheelEvent
from PySide6.QtWidgets import QApplication
from pytestqt.qtbot import QtBot

from core.asset_catalog import TileSlice
from core.autotile import compute_autotile_mask
from core.hex_math import hex_neighbors
from core.map_model import HexMap, load_map, validate_map_dict
from core.project_model import load_project, save_project
from editor.app import EditorMainWindow
from editor.asset_palette import TILE_SLICE_ROLE


def _hex_point(window: EditorMainWindow, q: int, r: int) -> QPoint:
    pos = window.canvas.hex_to_screen(q, r)
    return QPoint(int(round(pos.x())), int(round(pos.y())))


def _drag_canvas_coords(
    qtbot: QtBot,
    window: EditorMainWindow,
    coords: list[tuple[int, int]],
) -> None:
    """Executa clique + arraste real no canvas passando pelas células informadas."""
    assert len(coords) >= 2
    points = [_hex_point(window, q, r) for q, r in coords]
    qtbot.mousePress(window.canvas, Qt.MouseButton.LeftButton, pos=points[0])
    for pt in points[1:]:
        qtbot.mouseMove(window.canvas, pos=pt)
    qtbot.mouseRelease(window.canvas, Qt.MouseButton.LeftButton, pos=points[-1])


def _drag_select_cells(
    qtbot: QtBot,
    window: EditorMainWindow,
    start_coord: tuple[int, int],
    end_coord: tuple[int, int],
) -> None:
    """Simula seleção retangular real no canvas entre duas células hexagonais."""
    p0 = window.canvas.hex_to_screen(*start_coord)
    p1 = window.canvas.hex_to_screen(*end_coord)
    start_pt = QPoint(int(round(p0.x())) - 8, int(round(p0.y())) - 8)
    end_pt = QPoint(int(round(p1.x())) + 8, int(round(p1.y())) + 8)
    qtbot.mousePress(window.canvas, Qt.MouseButton.LeftButton, pos=start_pt)
    qtbot.mouseMove(window.canvas, pos=end_pt)
    qtbot.mouseRelease(window.canvas, Qt.MouseButton.LeftButton, pos=end_pt)


def _palette_filenames(list_widget) -> list[str]:
    files: list[str] = []
    for row in range(list_widget.count()):
        item = list_widget.item(row)
        tile_slice = item.data(TILE_SLICE_ROLE)
        assert isinstance(tile_slice, TileSlice)
        if not files or files[-1] != tile_slice.asset_file:
            files.append(tile_slice.asset_file)
    return files


def test_full_user_workflow_e2e(qtbot: QtBot, tmp_path: Path) -> None:
    """Percorre toda a jornada do usuário em um único fluxo contínuo em ``tmp_path``."""
    project_dir = tmp_path / "projeto_e2e"
    project_dir.mkdir(parents=True, exist_ok=True)

    # =========================================================================
    # 1. Projeto e Árvore de Mapas (004 + 012)
    # =========================================================================
    window = EditorMainWindow()
    qtbot.addWidget(window)
    window.set_assets_root(project_dir)
    window.show()
    qtbot.waitExposed(window)

    tree_panel = window.map_tree_panel
    initial_map_id = window.active_map_id

    # Cria mapa raiz "Mundo"
    qtbot.mouseClick(tree_panel.add_root_map_button, Qt.MouseButton.LeftButton)
    mundo_id = window.active_map_id
    assert mundo_id != initial_map_id
    tree_panel.rename_map(mundo_id, "Mundo")
    assert window.project.get_node(mundo_id).name == "Mundo"
    assert window.project.get_node(mundo_id).parent_id is None

    # Configura grade 6x6 confortável para o mapa Mundo
    window.set_map(HexMap.create_default(name="Mundo", width=6, height=6))

    # Cria submapa filho "Vila" dentro de "Mundo"
    qtbot.mouseClick(tree_panel.add_child_map_button, Qt.MouseButton.LeftButton)
    vila_id = window.active_map_id
    assert vila_id != mundo_id
    assert window.project.get_node(vila_id).parent_id == mundo_id
    tree_panel.rename_map(vila_id, "Vila")
    assert window.project.get_node(vila_id).name == "Vila"

    # Alterna entre "Mundo" e "Vila" e confirma sincronia dos painéis
    mundo_item = tree_panel.item_for_map(mundo_id)
    vila_item = tree_panel.item_for_map(vila_id)
    assert mundo_item is not None
    assert vila_item is not None

    tree_panel.tree_widget.setCurrentItem(mundo_item)
    assert window.active_map_id == mundo_id
    assert window.canvas.map_data is window.map_data
    assert window.layers_panel.map_data is window.map_data
    assert window.minimap_widget.map_data is window.map_data

    tree_panel.tree_widget.setCurrentItem(vila_item)
    assert window.active_map_id == vila_id
    assert window.canvas.map_data is window.map_data
    assert window.layers_panel.map_data is window.map_data
    assert window.minimap_widget.map_data is window.map_data
    vila_map = window.map_data

    # Volta para "Mundo" para seguir o fluxo principal
    tree_panel.tree_widget.setCurrentItem(mundo_item)
    assert window.active_map_id == mundo_id
    window.canvas.set_pan(180.0, 150.0)

    # =========================================================================
    # 2. Gerador de Assets e Paleta (005 + 011 + 014)
    # =========================================================================
    window.asset_generator_action.trigger()
    gen_dialog = window.asset_generator_dialog
    assert gen_dialog is not None
    qtbot.waitExposed(gen_dialog)

    # Gera 1 autotile (Alta Fantasia, Externo)
    gen_dialog.kind_combo.setCurrentIndex(gen_dialog.kind_combo.findData("autotile"))
    gen_dialog.theme_combo.setCurrentIndex(
        gen_dialog.theme_combo.findData("alta_fantasia")
    )
    gen_dialog.environment_combo.setCurrentIndex(
        gen_dialog.environment_combo.findData("externo")
    )
    gen_dialog.seed_spin.setValue(42)
    gen_dialog.filename_edit.setText("floresta_alta_fantasia.png")
    qtbot.mouseClick(gen_dialog.generate_button, Qt.MouseButton.LeftButton)

    autotile_path = project_dir / "assets" / "autotiles" / "floresta_alta_fantasia.png"
    assert autotile_path.is_file()
    assert window.asset_palette.tab_widget.currentIndex() == 0
    assert window.asset_palette.autotiles_list.count() == 64

    # Gera 1 spritesheet vertical / tile fixo (Medieval, Interno)
    gen_dialog.kind_combo.setCurrentIndex(gen_dialog.kind_combo.findData("tile"))
    gen_dialog.theme_combo.setCurrentIndex(
        gen_dialog.theme_combo.findData("medieval")
    )
    gen_dialog.environment_combo.setCurrentIndex(
        gen_dialog.environment_combo.findData("interno")
    )
    gen_dialog.cols_spin.setValue(2)
    gen_dialog.rows_spin.setValue(2)
    gen_dialog.seed_spin.setValue(77)
    gen_dialog.filename_edit.setText("z_objetos_medieval.png")
    qtbot.mouseClick(gen_dialog.generate_button, Qt.MouseButton.LeftButton)

    # Gera um segundo tile para confirmar ordenação alfabética na aba Tiles
    gen_dialog.filename_edit.setText("a_bau_medieval.png")
    qtbot.mouseClick(gen_dialog.generate_button, Qt.MouseButton.LeftButton)
    gen_dialog.close()

    assert (project_dir / "assets" / "tiles" / "z_objetos_medieval.png").is_file()
    assert (project_dir / "assets" / "tiles" / "a_bau_medieval.png").is_file()
    assert window.asset_palette.tab_widget.currentIndex() == 1
    assert _palette_filenames(window.asset_palette.autotiles_list) == [
        "floresta_alta_fantasia.png"
    ]
    assert _palette_filenames(window.asset_palette.tiles_list) == [
        "a_bau_medieval.png",
        "z_objetos_medieval.png",
    ]
    assert window.canvas.asset_catalog is window.asset_catalog

    # =========================================================================
    # 3. Pintura, Autotile, Flood Fill e Undo/Redo (006 + 008 + 009)
    # =========================================================================
    window.set_active_layer("ground")
    ground_layer = window.map_data.get_layer("ground")
    assert ground_layer is not None

    # Seleciona o autotile gerado pela paleta
    assert window.asset_palette.select_asset(
        "autotile", "floresta_alta_fantasia.png", 0, emit_signal=True
    )
    assert window.active_tile_template.asset_kind == "autotile"
    assert window.active_tile_template.asset_file == "floresta_alta_fantasia.png"

    # Balde (F) preenche toda a camada ground vazia em lote
    qtbot.keyClick(window, Qt.Key.Key_F)
    assert window.active_tool == "bucket"
    qtbot.mouseClick(
        window.canvas, Qt.MouseButton.LeftButton, pos=_hex_point(window, 1, 1)
    )
    assert len(ground_layer.tiles) == 36
    for coord, tile in ground_layer.tiles.items():
        assert tile.asset_file == "floresta_alta_fantasia.png"
        assert tile.autotile_mask == compute_autotile_mask(ground_layer, *coord)
    assert window.history.undo_count == 1

    # Borracha (E) em arraste real sobre (2, 2) e (3, 2)
    qtbot.keyClick(window, Qt.Key.Key_E)
    assert window.active_tool == "eraser"
    erased_coords = [(2, 2), (3, 2)]
    _drag_canvas_coords(qtbot, window, erased_coords)
    for coord in erased_coords:
        assert coord not in ground_layer.tiles

    # Confirma recálculo das bordas vizinhas após apagar
    neighbors_of_erased = {
        nb
        for c in erased_coords
        for nb in hex_neighbors(*c)
        if nb in ground_layer.tiles
    }
    assert len(neighbors_of_erased) > 0
    for nb in neighbors_of_erased:
        assert ground_layer.tiles[nb].autotile_mask == compute_autotile_mask(
            ground_layer, *nb
        )
    assert window.history.undo_count == 2

    # Pincel (B) em arraste real repintando (2, 2) e (3, 2)
    qtbot.keyClick(window, Qt.Key.Key_B)
    assert window.active_tool == "brush"
    _drag_canvas_coords(qtbot, window, erased_coords)
    for coord in erased_coords:
        assert coord in ground_layer.tiles
        assert ground_layer.tiles[coord].autotile_mask == compute_autotile_mask(
            ground_layer, *coord
        )
    for nb in neighbors_of_erased:
        assert ground_layer.tiles[nb].autotile_mask == compute_autotile_mask(
            ground_layer, *nb
        )
    assert window.history.undo_count == 3

    # Ctrl+Z desfaz o arraste do pincel em lote; Ctrl+Y refaz em lote
    qtbot.keyClick(window, Qt.Key.Key_Z, Qt.KeyboardModifier.ControlModifier)
    for coord in erased_coords:
        assert coord not in ground_layer.tiles
    qtbot.keyClick(window, Qt.Key.Key_Y, Qt.KeyboardModifier.ControlModifier)
    for coord in erased_coords:
        assert coord in ground_layer.tiles
        assert ground_layer.tiles[coord].autotile_mask == compute_autotile_mask(
            ground_layer, *coord
        )

    # =========================================================================
    # 4. Camadas, Objetos 3D e Transformação (003 + 007 + 010 + 012)
    # =========================================================================
    window.set_active_layer("objects")
    objects_layer = window.map_data.get_layer("objects")
    assert objects_layer is not None

    # Seleciona tile fixo do spritesheet gerado na paleta e pinta em (2, 2)
    assert window.asset_palette.select_asset(
        "tile", "z_objetos_medieval.png", 0, emit_signal=True
    )
    qtbot.keyClick(window, Qt.Key.Key_B)
    qtbot.mouseClick(
        window.canvas, Qt.MouseButton.LeftButton, pos=_hex_point(window, 2, 2)
    )
    assert (2, 2) in objects_layer.tiles
    assert objects_layer.tiles[(2, 2)].asset_file == "z_objetos_medieval.png"

    # Seleciona o objeto (V) e ajusta scale=1.5, offset_x=12.0, offset_y=-8.0 pelo inspetor
    qtbot.keyClick(window, Qt.Key.Key_V)
    assert window.active_tool == "select"
    qtbot.mouseClick(
        window.canvas, Qt.MouseButton.LeftButton, pos=_hex_point(window, 2, 2)
    )
    assert window.canvas.selected_hex == (2, 2)
    assert window.transform_inspector.isVisible()

    window.transform_inspector.scale_spin.setValue(1.5)
    window.transform_inspector.scale_spin.editingFinished.emit()
    window.transform_inspector.offset_x_spin.setValue(12.0)
    window.transform_inspector.offset_x_spin.editingFinished.emit()
    window.transform_inspector.offset_y_spin.setValue(-8.0)
    window.transform_inspector.offset_y_spin.editingFinished.emit()

    transformed_obj = objects_layer.tiles[(2, 2)]
    assert transformed_obj.scale == pytest.approx(1.5)
    assert transformed_obj.offset_x == pytest.approx(12.0)
    assert transformed_obj.offset_y == pytest.approx(-8.0)

    # Adiciona 5ª camada extra pelo botão real da UI
    layers_panel = window.layers_panel
    assert layers_panel.layer_count() == 4
    qtbot.mouseClick(layers_panel.add_layer_button, Qt.MouseButton.LeftButton)
    assert layers_panel.layer_count() == 5
    extra_layer_id = window.map_data.layers[-1].id
    assert window.active_layer_id == extra_layer_id
    layers_panel.rename_layer(extra_layer_id, "Clima")
    extra_row = layers_panel.row_widget_for_layer(extra_layer_id)
    assert extra_row is not None

    # Trava a 5ª camada e confirma que pincel e borracha não a alteram
    qtbot.mouseClick(extra_row.lock_button, Qt.MouseButton.LeftButton)
    assert window.map_data.get_layer(extra_layer_id).locked is True

    qtbot.keyClick(window, Qt.Key.Key_B)
    qtbot.mouseClick(
        window.canvas, Qt.MouseButton.LeftButton, pos=_hex_point(window, 1, 1)
    )
    assert window.map_data.get_layer(extra_layer_id).tiles == {}

    qtbot.keyClick(window, Qt.Key.Key_E)
    qtbot.mouseClick(
        window.canvas, Qt.MouseButton.LeftButton, pos=_hex_point(window, 1, 1)
    )
    assert window.map_data.get_layer(extra_layer_id).tiles == {}

    # Testa visibilidade, opacidade e reordenação na 5ª camada
    qtbot.mouseClick(extra_row.visibility_checkbox, Qt.MouseButton.LeftButton)
    assert window.map_data.get_layer(extra_layer_id).visible is False

    extra_row.opacity_slider.setValue(60)
    assert window.map_data.get_layer(extra_layer_id).opacity == pytest.approx(
        0.6, abs=0.01
    )

    qtbot.mouseClick(layers_panel.move_down_button, Qt.MouseButton.LeftButton)
    assert window.map_data.get_layer(extra_layer_id).z_index == 3
    qtbot.mouseClick(layers_panel.move_up_button, Qt.MouseButton.LeftButton)
    assert window.map_data.get_layer(extra_layer_id).z_index == 4

    # =========================================================================
    # 5. Copiar/Colar Região (013)
    # =========================================================================
    window.set_active_layer("objects")
    qtbot.keyClick(window, Qt.Key.Key_V)
    _drag_select_cells(qtbot, window, (2, 2), (2, 2))
    assert (2, 2) in window.canvas.selected_region

    qtbot.keyClick(window, Qt.Key.Key_C, Qt.KeyboardModifier.ControlModifier)
    assert not window.clipboard.is_empty

    # Clica no destino (4, 3) e cola com Ctrl+V
    qtbot.mouseClick(
        window.canvas, Qt.MouseButton.LeftButton, pos=_hex_point(window, 4, 3)
    )
    assert window.canvas.hovered_hex == (4, 3)
    qtbot.keyClick(window, Qt.Key.Key_V, Qt.KeyboardModifier.ControlModifier)

    pasted_obj = objects_layer.tiles.get((4, 3))
    assert pasted_obj is not None
    assert pasted_obj.asset_file == "z_objetos_medieval.png"
    assert pasted_obj.scale == pytest.approx(1.5)
    assert pasted_obj.offset_x == pytest.approx(12.0)
    assert pasted_obj.offset_y == pytest.approx(-8.0)

    # 1 Ctrl+Z desfaz a colagem inteira; 1 Ctrl+Y refaz para manter no salvamento
    qtbot.keyClick(window, Qt.Key.Key_Z, Qt.KeyboardModifier.ControlModifier)
    assert (4, 3) not in objects_layer.tiles
    qtbot.keyClick(window, Qt.Key.Key_Y, Qt.KeyboardModifier.ControlModifier)
    assert (4, 3) in objects_layer.tiles

    # =========================================================================
    # 6. Minimapa, Grade, Zoom e Pan (007 + 012)
    # =========================================================================
    grid_before = window.canvas.show_grid
    qtbot.keyClick(window, Qt.Key.Key_G)
    assert window.canvas.show_grid is (not grid_before)
    qtbot.keyClick(window, Qt.Key.Key_G)
    assert window.canvas.show_grid is grid_before

    zoom_before = window.canvas.zoom
    wheel_pos = QPointF(window.canvas.width() / 2.0, window.canvas.height() / 2.0)
    wheel_event = QWheelEvent(
        wheel_pos,
        window.canvas.mapToGlobal(wheel_pos.toPoint()).toPointF(),
        QPoint(0, 0),
        QPoint(0, 120),
        Qt.MouseButton.NoButton,
        Qt.KeyboardModifier.NoModifier,
        Qt.ScrollPhase.NoScrollPhase,
        False,
    )
    QApplication.sendEvent(window.canvas, wheel_event)
    assert window.canvas.zoom > zoom_before

    pan_before = (window.canvas.pan_x, window.canvas.pan_y)
    minimap = window.minimap_widget
    click_minimap_pt = QPoint(int(minimap.width() * 0.25), int(minimap.height() * 0.25))
    qtbot.mouseClick(minimap, Qt.MouseButton.LeftButton, pos=click_minimap_pt)
    assert (window.canvas.pan_x, window.canvas.pan_y) != pan_before

    # =========================================================================
    # 7. Persistência e Exportação (003 + 004 + 015)
    # =========================================================================
    mundo_map_before_save = window.map_data
    expected_ground_masks = {
        coord: tile.autotile_mask
        for coord, tile in mundo_map_before_save.get_layer("ground").tiles.items()
    }

    save_project(window.project, project_dir)
    window.project.save_node_map(mundo_id, mundo_map_before_save, project_dir)
    window.project.save_node_map(vila_id, vila_map, project_dir)
    assert window.close() is True

    # Reabre em um novo EditorMainWindow() e valida integridade completa
    reopened = EditorMainWindow()
    qtbot.addWidget(reopened)
    reopened.set_assets_root(project_dir)
    reopened.show()
    qtbot.waitExposed(reopened)

    reloaded_project = load_project(project_dir)
    reloaded_mundo = reloaded_project.load_node_map(mundo_id, project_dir)
    reopened.project = reloaded_project
    reopened.map_tree_panel.set_project(reloaded_project, active_map_id=mundo_id)
    reopened.set_map(reloaded_mundo)

    assert reloaded_project.get_node(mundo_id).name == "Mundo"
    assert reloaded_project.get_node(vila_id).name == "Vila"
    assert reloaded_project.get_node(vila_id).parent_id == mundo_id
    assert reopened.map_tree_panel.item_for_map(mundo_id) is not None
    assert reopened.map_tree_panel.item_for_map(vila_id) is not None

    assert len(reopened.map_data.layers) == 5
    reopened_extra = reopened.map_data.get_layer(extra_layer_id)
    assert reopened_extra is not None
    assert reopened_extra.name == "Clima"
    assert reopened_extra.locked is True
    assert reopened_extra.visible is False
    assert reopened_extra.opacity == pytest.approx(0.6, abs=0.01)

    reopened_ground = reopened.map_data.get_layer("ground")
    assert reopened_ground is not None
    assert len(reopened_ground.tiles) == 36
    for coord, expected_mask in expected_ground_masks.items():
        assert reopened_ground.tiles[coord].autotile_mask == expected_mask

    reopened_objects = reopened.map_data.get_layer("objects")
    assert reopened_objects is not None
    for coord in ((2, 2), (4, 3)):
        tile = reopened_objects.tiles.get(coord)
        assert tile is not None
        assert tile.asset_file == "z_objetos_medieval.png"
        assert tile.scale == pytest.approx(1.5)
        assert tile.offset_x == pytest.approx(12.0)
        assert tile.offset_y == pytest.approx(-8.0)

    # Exportação JSON validada contra schemas/map.schema.json
    reopened.export_action.trigger()
    export_dialog = reopened.export_dialog
    assert export_dialog is not None
    qtbot.waitExposed(export_dialog)

    json_out = tmp_path / "mundo_exportado.json"
    export_dialog.set_format("json")
    export_dialog.set_output_path(json_out)
    qtbot.mouseClick(export_dialog.export_button, Qt.MouseButton.LeftButton)

    assert json_out.is_file()
    raw_json = json.loads(json_out.read_text(encoding="utf-8"))
    validate_map_dict(raw_json)
    exported_map = load_map(json_out)
    assert exported_map.get_tile("objects", 4, 3) is not None
    assert exported_map.get_tile("objects", 4, 3).scale == pytest.approx(1.5)

    # Exportação PNG transparente validada via QImage com pixels alpha == 0
    reopened.export_action.trigger()
    export_dialog = reopened.export_dialog
    assert export_dialog is not None
    qtbot.waitExposed(export_dialog)

    png_out = tmp_path / "mundo_transparente.png"
    export_dialog.set_format("png")
    export_dialog.transparent_bg_checkbox.setChecked(True)
    export_dialog.include_grid_checkbox.setChecked(False)
    export_dialog.set_output_path(png_out)
    qtbot.mouseClick(export_dialog.export_button, Qt.MouseButton.LeftButton)

    assert png_out.is_file()
    png_img = QImage(str(png_out))
    assert not png_img.isNull()
    assert png_img.width() > 0
    assert png_img.height() > 0
    assert png_img.pixelColor(0, 0).alpha() == 0

    assert reopened.close() is True
