"""Testes unitários para o modelo de mapa, camadas dinâmicas e persistência JSON."""

from __future__ import annotations

import json
from pathlib import Path

import jsonschema
import pytest

from core import (
    HexMap,
    MapLayer,
    PlacedTile,
    TileInstance,
    load_map,
    save_map,
    validate_map_dict,
)


def test_default_map_starts_with_four_expected_layers() -> None:
    hex_map = HexMap.create_default(name="Mapa Inicial", width=20, height=15)

    assert len(hex_map.layers) == 4
    assert [(layer.id, layer.name, layer.z_index) for layer in hex_map.layers] == [
        ("ground", "Chão", 0),
        ("ground_decor", "Decoração de Chão", 1),
        ("objects", "Objetos", 2),
        ("overhead", "Alados / Aéreo", 3),
    ]
    for layer in hex_map.layers:
        assert layer.visible is True
        assert layer.opacity == 1.0
        assert layer.locked is False
        assert layer.tiles == {}


def test_hex_map_constructor_also_creates_four_default_layers() -> None:
    hex_map = HexMap()
    assert [layer.id for layer in hex_map.layers] == [
        "ground",
        "ground_decor",
        "objects",
        "overhead",
    ]


def test_dynamic_layers_add_rename_reorder_move_and_remove() -> None:
    hex_map = HexMap.create_default()

    # Adiciona 2 camadas extras (total = 6 > 5, sem limite fixo)
    hex_map.add_layer("lighting", "Iluminação", opacity=0.75)
    hex_map.add_layer("weather", "Clima", visible=False, index=2)
    assert len(hex_map.layers) == 6
    assert [layer.id for layer in hex_map.layers] == [
        "ground",
        "ground_decor",
        "weather",
        "objects",
        "overhead",
        "lighting",
    ]
    assert [layer.z_index for layer in hex_map.layers] == [0, 1, 2, 3, 4, 5]

    # Rejeita id duplicado
    with pytest.raises(ValueError, match="duplicado|existe"):
        hex_map.add_layer("lighting", "Duplicada")

    # Renomeia camada
    renamed = hex_map.rename_layer("lighting", "Luzes Dinâmicas")
    assert renamed.name == "Luzes Dinâmicas"
    assert hex_map.get_layer("lighting") is renamed

    # Reordena todas as camadas
    new_order = [
        "lighting",
        "ground",
        "ground_decor",
        "objects",
        "overhead",
        "weather",
    ]
    hex_map.reorder_layers(new_order)
    assert [layer.id for layer in hex_map.layers] == new_order
    assert [layer.z_index for layer in hex_map.layers] == [0, 1, 2, 3, 4, 5]

    # Move camada individual
    hex_map.move_layer("weather", 1)
    assert hex_map.layers[1].id == "weather"
    assert [layer.z_index for layer in hex_map.layers] == [0, 1, 2, 3, 4, 5]

    # Remove camada e reindexa
    removed = hex_map.remove_layer("weather")
    assert removed.id == "weather"
    assert len(hex_map.layers) == 5
    assert [layer.z_index for layer in hex_map.layers] == [0, 1, 2, 3, 4]

    # Erro ao remover id inexistente
    with pytest.raises(KeyError):
        hex_map.remove_layer("nao_existe")


def test_tile_operations_coexistence_and_locked_layer() -> None:
    hex_map = HexMap.create_default()

    ground_tile = PlacedTile(
        tileset_id="terrain_grass",
        tile_id="grass_01",
        autotile_mask=42,
        anchor="center",
        asset_kind="autotile",
        asset_file="grass.png",
    )
    castle_tile = TileInstance(
        tileset_id="props_buildings",
        tile_id="castle_large",
        scale=1.3,
        offset_x=4.0,
        offset_y=-8.0,
        anchor="bottom_center",
        asset_kind="tile",
        asset_file="props.png",
        tile_index=7,
    )

    hex_map.set_tile("ground", 2, -1, ground_tile)
    hex_map.set_tile("objects", 2, -1, castle_tile)

    assert hex_map.get_tile("ground", 2, -1) == ground_tile
    assert hex_map.get_tile("objects", 2, -1) == castle_tile
    assert hex_map.get_tile("overhead", 2, -1) is None

    # Bloqueia camada objects
    objects_layer = hex_map.get_layer("objects")
    assert objects_layer is not None
    objects_layer.locked = True

    with pytest.raises(PermissionError):
        hex_map.set_tile("objects", 2, -1, ground_tile)
    with pytest.raises(PermissionError):
        hex_map.remove_tile("objects", 2, -1)

    # Desbloqueia e remove
    objects_layer.locked = False
    removed = hex_map.remove_tile("objects", 2, -1)
    assert removed == castle_tile
    assert hex_map.get_tile("objects", 2, -1) is None


def test_domain_validations_for_tile_and_layer() -> None:
    with pytest.raises(ValueError):
        PlacedTile(tileset_id="ts", tile_id="t1", scale=0.1)
    with pytest.raises(ValueError):
        PlacedTile(tileset_id="ts", tile_id="t1", scale=4.5)
    with pytest.raises(ValueError):
        PlacedTile(tileset_id="ts", tile_id="t1", autotile_mask=64)
    with pytest.raises(ValueError):
        PlacedTile(tileset_id="ts", tile_id="t1", tile_index=-1)
    with pytest.raises(ValueError):
        MapLayer(id="bad", name="Bad", opacity=1.5)
    with pytest.raises(ValueError):
        MapLayer(id="bad", name="Bad", opacity=-0.1)


def test_to_dict_and_from_dict_roundtrip_with_negative_coords() -> None:
    hex_map = HexMap.create_default(
        name="Reino do Norte",
        width=24,
        height=18,
        hex_size=40.0,
        iso_y_scale=0.68,
        orientation="flat_top",
    )
    hex_map.set_tile(
        "ground",
        -2,
        5,
        PlacedTile(
            tileset_id="terrain_snow",
            tile_id="snow_01",
            autotile_mask=15,
            asset_kind="autotile",
            asset_file="snow.png",
        ),
    )
    hex_map.set_tile(
        "objects",
        -2,
        5,
        PlacedTile(
            tileset_id="props_nature",
            tile_id="mountain_peak",
            scale=1.5,
            offset_x=2.5,
            offset_y=-10.0,
            anchor="bottom_center",
            asset_kind="tile",
            asset_file="mountains.png",
            tile_index=3,
        ),
    )

    payload = hex_map.to_dict()
    validate_map_dict(payload)
    assert "-2,5" in payload["layers"][0]["tiles"]
    assert "-2,5" in payload["layers"][2]["tiles"]

    restored = HexMap.from_dict(payload)
    assert restored == hex_map
    assert restored.get_tile("ground", -2, 5) == hex_map.get_tile("ground", -2, 5)
    assert restored.get_tile("objects", -2, 5) == hex_map.get_tile("objects", -2, 5)


def test_save_map_and_load_map_roundtrip(tmp_path: Path) -> None:
    hex_map = HexMap.create_default(name="Ilha Hexagonal")
    hex_map.add_layer("fog", "Névoa", opacity=0.4)
    hex_map.set_tile(
        "objects",
        3,
        4,
        PlacedTile(
            tileset_id="props",
            tile_id="tower",
            scale=1.3,
            offset_x=-1.5,
            offset_y=-6.0,
            anchor="bottom_center",
            asset_kind="tile",
            asset_file="props.png",
            tile_index=12,
        ),
    )

    file_path = tmp_path / "maps" / "ilha.hexmap.json"
    saved = save_map(hex_map, file_path)
    assert saved == file_path
    assert file_path.exists()

    loaded = load_map(file_path)
    assert loaded == hex_map


def test_load_map_rejects_invalid_json_against_schema(tmp_path: Path) -> None:
    # 1. Campo obrigatório ausente ("name")
    missing_field = HexMap.create_default().to_dict()
    del missing_field["name"]
    p1 = tmp_path / "missing_name.json"
    p1.write_text(json.dumps(missing_field), encoding="utf-8")
    with pytest.raises(jsonschema.ValidationError):
        load_map(p1)

    # 2. opacity fora de faixa
    bad_opacity = HexMap.create_default().to_dict()
    bad_opacity["layers"][0]["opacity"] = 1.5
    p2 = tmp_path / "bad_opacity.json"
    p2.write_text(json.dumps(bad_opacity), encoding="utf-8")
    with pytest.raises(jsonschema.ValidationError):
        load_map(p2)

    # 3. asset_kind inválido e campo extra (additionalProperties: false)
    bad_tile = HexMap.create_default().to_dict()
    bad_tile["layers"][0]["tiles"]["0,0"] = {
        "tileset_id": "ts",
        "tile_id": "t1",
        "asset_kind": "invalido",
    }
    p3 = tmp_path / "bad_asset_kind.json"
    p3.write_text(json.dumps(bad_tile), encoding="utf-8")
    with pytest.raises(jsonschema.ValidationError):
        load_map(p3)

    # 4. scale fora da faixa + propriedade extra proibida
    extra_prop = HexMap.create_default().to_dict()
    extra_prop["unexpected_key"] = True
    p4 = tmp_path / "extra_prop.json"
    p4.write_text(json.dumps(extra_prop), encoding="utf-8")
    with pytest.raises(jsonschema.ValidationError):
        load_map(p4)
