"""Testes unitários para exportação JSON validada e renderização PNG completa."""

from __future__ import annotations

import json
from pathlib import Path

import jsonschema
import pytest
from PySide6.QtGui import QColor, QImage

from core.map_model import HexMap, PlacedTile, load_map, save_map, validate_map_dict
from editor.canvas import export_map_to_png, render_map_to_image


def test_save_map_validates_schema_and_roundtrips(tmp_path: Path) -> None:
    hex_map = HexMap.create_default(name="Mapa Exportação", width=6, height=5)
    hex_map.set_tile(
        "ground",
        1,
        1,
        PlacedTile(tileset_id="terrain.png", tile_id="0", anchor="center"),
    )
    hex_map.set_tile(
        "objects",
        2,
        2,
        PlacedTile(
            tileset_id="trees.png",
            tile_id="3",
            scale=1.3,
            offset_x=4.5,
            offset_y=-6.0,
            anchor="bottom_center",
        ),
    )

    out_path = tmp_path / "mapa.json"
    saved = save_map(hex_map, out_path)
    assert saved == out_path
    assert out_path.exists()

    raw = json.loads(out_path.read_text(encoding="utf-8"))
    validate_map_dict(raw)

    reloaded = load_map(out_path)
    assert reloaded.name == "Mapa Exportação"
    obj_tile = reloaded.get_tile("objects", 2, 2)
    assert obj_tile is not None
    assert obj_tile.scale == pytest.approx(1.3)
    assert obj_tile.offset_x == pytest.approx(4.5)
    assert obj_tile.offset_y == pytest.approx(-6.0)
    assert obj_tile.anchor == "bottom_center"


def test_validate_map_dict_rejects_invalid_payload() -> None:
    hex_map = HexMap.create_default(name="Inválido")
    bad_data = hex_map.to_dict()
    bad_data["iso_y_scale"] = 2.5

    with pytest.raises(jsonschema.ValidationError):
        validate_map_dict(bad_data)


def test_render_map_to_image_transparent_and_solid_backgrounds(tmp_path: Path) -> None:
    hex_map = HexMap.create_default(name="Mapa PNG", width=4, height=4)
    hex_map.set_tile(
        "ground",
        2,
        2,
        PlacedTile(tileset_id="terrain.png", tile_id="0"),
    )

    transparent_path = tmp_path / "transparent.png"
    export_map_to_png(
        hex_map,
        transparent_path,
        transparent_background=True,
        include_grid=False,
    )
    img_transparent = QImage(str(transparent_path))
    assert not img_transparent.isNull()
    assert img_transparent.width() > 0
    assert img_transparent.height() > 0
    assert img_transparent.pixelColor(0, 0).alpha() == 0

    solid_color = QColor(45, 90, 135, 255)
    solid_path = tmp_path / "solid.png"
    export_map_to_png(
        hex_map,
        solid_path,
        transparent_background=False,
        background_color=solid_color,
        include_grid=False,
    )
    img_solid = QImage(str(solid_path))
    assert not img_solid.isNull()
    corner = img_solid.pixelColor(0, 0)
    assert corner.alpha() == 255
    assert (corner.red(), corner.green(), corner.blue()) == (45, 90, 135)


def test_render_map_to_image_respects_grid_and_layer_visibility() -> None:
    empty_map = HexMap.create_default(name="Vazio", width=3, height=3)
    without_grid = render_map_to_image(
        empty_map,
        transparent_background=True,
        include_grid=False,
    )
    with_grid = render_map_to_image(
        empty_map,
        transparent_background=True,
        include_grid=True,
    )
    assert without_grid != with_grid

    vis_map = HexMap.create_default(name="Visibilidade", width=3, height=3)
    vis_map.set_tile(
        "ground",
        1,
        1,
        PlacedTile(tileset_id="terrain.png", tile_id="1"),
    )
    img_visible = render_map_to_image(vis_map, transparent_background=True)
    ground_layer = vis_map.get_layer("ground")
    assert ground_layer is not None
    ground_layer.visible = False
    img_hidden = render_map_to_image(vis_map, transparent_background=True)
    assert img_visible != img_hidden
