"""Testes reais de UI para os painéis da barra lateral esquerda (mudança 012)."""

from __future__ import annotations

import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtWidgets import QLabel

from core.map_model import PlacedTile
from editor.app import EditorMainWindow


def test_sidebar_replaces_placeholders_and_toggles_sections(qtbot) -> None:
    """Remove placeholders antigos e permite recolher/expandir seções na barra lateral."""
    window = EditorMainWindow()
    qtbot.addWidget(window)
    window.show()
    qtbot.waitExposed(window)

    labels = [lbl.text() for lbl in window.sidebar_dock.findChildren(QLabel)]
    assert "Camadas (em breve)" not in labels
    assert "Minimapa (em breve)" not in labels

    assert window.layers_section.is_expanded is True
    assert window.layers_panel.isVisible() is True

    qtbot.mouseClick(window.layers_section.header_button, Qt.MouseButton.LeftButton)
    assert window.layers_section.is_expanded is False
    assert window.layers_panel.isVisible() is False

    qtbot.mouseClick(window.layers_section.header_button, Qt.MouseButton.LeftButton)
    assert window.layers_section.is_expanded is True
    assert window.layers_panel.isVisible() is True


def test_layers_panel_crud_controls_and_z_index_reordering(qtbot) -> None:
    """Valida 4 camadas padrão + N extras, visibilidade, trava, opacidade e z_index."""
    window = EditorMainWindow()
    qtbot.addWidget(window)
    window.show()
    qtbot.waitExposed(window)

    panel = window.layers_panel
    assert panel.layer_count() == 4
    assert panel.layer_ids_in_display_order() == [
        "overhead",
        "objects",
        "ground_decor",
        "ground",
    ]

    # Adiciona 5ª e 6ª camada pelo botão real da UI
    qtbot.mouseClick(panel.add_layer_button, Qt.MouseButton.LeftButton)
    qtbot.mouseClick(panel.add_layer_button, Qt.MouseButton.LeftButton)
    assert panel.layer_count() == 6
    assert len(window.map_data.layers) == 6
    assert [layer.z_index for layer in window.map_data.layers] == [0, 1, 2, 3, 4, 5]

    sixth_id = window.map_data.layers[-1].id
    assert window.active_layer_id == sixth_id

    # Renomeia a 6ª camada
    panel.rename_layer(sixth_id, "Efeitos Climáticos")
    sixth_row = panel.row_widget_for_layer(sixth_id)
    assert sixth_row is not None
    assert sixth_row.name_label.text() == "Efeitos Climáticos"
    assert window.map_data.get_layer(sixth_id).name == "Efeitos Climáticos"

    # Alterna visibilidade via UI
    qtbot.mouseClick(sixth_row.visibility_checkbox, Qt.MouseButton.LeftButton)
    assert window.map_data.get_layer(sixth_id).visible is False

    # Alterna trava via UI e confirma bloqueio de pintura no canvas
    qtbot.mouseClick(sixth_row.lock_button, Qt.MouseButton.LeftButton)
    assert window.map_data.get_layer(sixth_id).locked is True

    click_pt = window.canvas.hex_to_screen(2, 2).toPoint()
    qtbot.mouseClick(window.canvas, Qt.MouseButton.LeftButton, pos=click_pt)
    assert window.map_data.get_layer(sixth_id).tiles == {}

    # Ajusta opacidade via slider real
    sixth_row.opacity_slider.setValue(40)
    assert window.map_data.get_layer(sixth_id).opacity == pytest.approx(0.4, abs=0.01)

    # Reordena camada (descer e subir) e valida z_index no modelo
    assert panel.move_down_button.isEnabled() is True
    qtbot.mouseClick(panel.move_down_button, Qt.MouseButton.LeftButton)
    assert window.map_data.get_layer(sixth_id).z_index == 4

    qtbot.mouseClick(panel.move_up_button, Qt.MouseButton.LeftButton)
    assert window.map_data.get_layer(sixth_id).z_index == 5

    # Remove camadas extras até restar 1 e valida proteção contra remoção da última
    for _ in range(5):
        qtbot.mouseClick(panel.remove_layer_button, Qt.MouseButton.LeftButton)
    assert len(window.map_data.layers) == 1
    assert panel.remove_layer_button.isEnabled() is False


def test_map_tree_panel_hierarchy_actions_and_switching(qtbot) -> None:
    """Valida criação de mapa raiz/submapa, renomear, duplicar, ciclos e troca de mapa ativo."""
    window = EditorMainWindow()
    qtbot.addWidget(window)
    window.show()
    qtbot.waitExposed(window)

    tree_panel = window.map_tree_panel
    initial_id = window.active_map_id
    assert tree_panel.tree_widget.topLevelItemCount() == 1

    # Marca um tile no mapa inicial para confirmar preservação ao trocar de mapa
    window.map_data.set_tile(
        "ground",
        1,
        1,
        PlacedTile(tileset_id="default", tile_id="1"),
    )

    # Cria novo mapa raiz pelo botão da UI
    qtbot.mouseClick(tree_panel.add_root_map_button, Qt.MouseButton.LeftButton)
    root_id = window.active_map_id
    assert root_id != initial_id
    assert tree_panel.tree_widget.topLevelItemCount() == 2
    assert window.project.get_node(root_id).parent_id is None

    # Cria submapa filho do novo mapa raiz
    qtbot.mouseClick(tree_panel.add_child_map_button, Qt.MouseButton.LeftButton)
    child_id = window.active_map_id
    assert child_id != root_id
    assert window.project.get_node(child_id).parent_id == root_id
    root_item = tree_panel.item_for_map(root_id)
    assert root_item is not None
    assert root_item.childCount() == 1

    # Renomeia submapa
    tree_panel.rename_map(child_id, "Taverna")
    assert window.project.get_node(child_id).name == "Taverna"
    child_item = tree_panel.item_for_map(child_id)
    assert child_item is not None
    assert child_item.text(0) == "Taverna"

    # Duplica submapa
    qtbot.mouseClick(tree_panel.duplicate_map_button, Qt.MouseButton.LeftButton)
    dup_id = window.active_map_id
    assert dup_id not in {initial_id, root_id, child_id}
    assert window.project.get_node(dup_id).parent_id == root_id

    # Prevenção de ciclo: mover pai para dentro de filho é bloqueado
    assert tree_panel.move_map(root_id, new_parent_id=child_id) is False
    assert window.project.get_node(root_id).parent_id is None

    # Troca seleção de volta para o mapa inicial via QTreeWidget
    initial_item = tree_panel.item_for_map(initial_id)
    assert initial_item is not None
    tree_panel.tree_widget.setCurrentItem(initial_item)
    assert window.active_map_id == initial_id
    assert window.canvas.map_data is window.map_data
    assert window.layers_panel.map_data is window.map_data
    assert window.minimap_widget.map_data is window.map_data
    assert window.map_data.get_tile("ground", 1, 1) is not None

    # Exclui o submapa duplicado
    dup_item = tree_panel.item_for_map(dup_id)
    assert dup_item is not None
    tree_panel.tree_widget.setCurrentItem(dup_item)
    qtbot.mouseClick(tree_panel.delete_map_button, Qt.MouseButton.LeftButton)
    assert tree_panel.item_for_map(dup_id) is None


def test_minimap_click_and_drag_moves_canvas_camera(qtbot) -> None:
    """Valida renderização do minimapa e navegação da câmera via clique e arraste reais."""
    window = EditorMainWindow()
    qtbot.addWidget(window)
    window.show()
    qtbot.waitExposed(window)

    # Popula alguns tiles e ajusta opacidade/visibilidade para validar renderização
    window.map_data.set_tile(
        "ground", 0, 0, PlacedTile(tileset_id="default", tile_id="0")
    )
    window.map_data.set_tile(
        "objects", 3, 2, PlacedTile(tileset_id="default", tile_id="2")
    )
    window.map_data.get_layer("objects").opacity = 0.6
    window.map_data.get_layer("overhead").visible = False
    window.minimap_widget.refresh()

    pixmap = window.minimap_widget.grab()
    assert not pixmap.isNull()
    assert pixmap.width() > 0
    assert pixmap.height() > 0

    minimap = window.minimap_widget
    initial_pan = (window.canvas.pan_x, window.canvas.pan_y)

    # Clique real em região próxima ao canto superior esquerdo do minimapa
    pt_a = QPoint(int(minimap.width() * 0.25), int(minimap.height() * 0.25))
    qtbot.mouseClick(minimap, Qt.MouseButton.LeftButton, pos=pt_a)
    pan_a = (window.canvas.pan_x, window.canvas.pan_y)
    assert pan_a != initial_pan

    # Clique real em região oposta (canto inferior direito) desloca pan na direção esperada
    pt_b = QPoint(int(minimap.width() * 0.75), int(minimap.height() * 0.75))
    qtbot.mouseClick(minimap, Qt.MouseButton.LeftButton, pos=pt_b)
    pan_b = (window.canvas.pan_x, window.canvas.pan_y)
    assert pan_b[0] < pan_a[0]
    assert pan_b[1] < pan_a[1]

    # Arraste real no minimapa continua atualizando a câmera
    qtbot.mousePress(minimap, Qt.MouseButton.LeftButton, pos=pt_b)
    qtbot.mouseMove(minimap, pt_a)
    qtbot.mouseRelease(minimap, Qt.MouseButton.LeftButton, pos=pt_a)
    pan_after_drag = (window.canvas.pan_x, window.canvas.pan_y)
    assert pan_after_drag[0] > pan_b[0]
    assert pan_after_drag[1] > pan_b[1]

    # Zoom no canvas atualiza o retângulo da viewport no minimapa
    vp_before = minimap.viewport_world_rect
    window.canvas.set_zoom(2.0)
    vp_after = minimap.viewport_world_rect
    assert vp_before is not None
    assert vp_after is not None
    assert vp_after != vp_before
