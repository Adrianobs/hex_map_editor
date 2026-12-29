"""Testes unitários para o modelo de projeto e árvore hierárquica de mapas."""

from __future__ import annotations

import json
from pathlib import Path

import jsonschema
import pytest

from core import (
    HexMap,
    MapNode,
    PlacedTile,
    Project,
    load_project,
    save_project,
    validate_project_dict,
)


def test_create_default_and_validate_schema() -> None:
    project = Project.create_default("Meu Jogo")
    assert project.schema_version == "1.0.0"
    assert project.name == "Meu Jogo"
    assert len(project.maps) == 1

    first = project.maps[0]
    assert first.id == "map_001"
    assert first.parent_id is None
    assert first.file == "maps/map_001.json"
    assert first.order == 0

    data = project.to_dict()
    validate_project_dict(data)


@pytest.mark.parametrize(
    "invalid_payload",
    [
        {"name": "Sem Versão", "maps": []},
        {"schema_version": "1.0.0", "maps": []},
        {"schema_version": "1.0.0", "name": "Sem Mapas"},
        {"schema_version": "invalid", "name": "Versão Inválida", "maps": []},
        {
            "schema_version": "1.0.0",
            "name": "Extra",
            "maps": [],
            "unexpected": True,
        },
        {
            "schema_version": "1.0.0",
            "name": "Order Negativo",
            "maps": [
                {
                    "id": "m1",
                    "name": "Mapa",
                    "file": "maps/m1.json",
                    "parent_id": None,
                    "children": [],
                    "order": -1,
                }
            ],
        },
    ],
)
def test_validate_project_dict_rejects_invalid_payloads(
    invalid_payload: dict[str, object],
) -> None:
    with pytest.raises(jsonschema.ValidationError):
        validate_project_dict(invalid_payload)


def test_multilevel_tree_creation_preorder_and_path() -> None:
    project = Project.create_default("RPG", initial_map_name=None)
    world = project.create_map("Mundo", map_id="world")
    continent = project.create_map("Continente", parent_id=world.id, map_id="continent")
    vila = project.create_map("Vila", parent_id=continent.id, map_id="vila")
    caverna = project.create_map("Caverna", parent_id=continent.id, map_id="caverna")
    ilha = project.create_map("Ilha", map_id="ilha")

    assert project.get_map_path(vila.id) == "Mundo > Continente > Vila"
    assert project.get_map_path(world.id) == "Mundo"
    assert [n.id for n in project.iter_maps_preorder()] == [
        world.id,
        continent.id,
        vila.id,
        caverna.id,
        ilha.id,
    ]
    assert [n.id for n in project.list_maps()] == [
        world.id,
        continent.id,
        vila.id,
        caverna.id,
        ilha.id,
    ]
    assert [n.id for n in project.get_children(continent.id)] == [vila.id, caverna.id]

    with pytest.raises(KeyError):
        project.create_map("Órfão", parent_id="nao_existe")


def test_rename_map() -> None:
    project = Project.create_default("RPG")
    node = project.rename_map("map_001", "Reino Central")
    assert node.name == "Reino Central"
    assert project.get_node("map_001").name == "Reino Central"

    with pytest.raises(ValueError):
        project.rename_map("map_001", "   ")


def test_duplicate_map_single_and_subtree_with_files(tmp_path: Path) -> None:
    project = Project.create_default("RPG", initial_map_name=None)
    world = project.create_map("Mundo", map_id="world")
    vila = project.create_map("Vila", parent_id=world.id, map_id="vila")

    world_map = HexMap(name=world.name, width=4, height=4)
    world_map.set_tile("ground", 0, 0, PlacedTile(tileset_id="ts", tile_id="grass"))
    vila_map = HexMap(name=vila.name, width=3, height=3)
    project.save_node_map(world.id, world_map, tmp_path)
    project.save_node_map(vila.id, vila_map, tmp_path)

    # Duplicação simples (sem filhos)
    dup_single = project.duplicate_map(
        world.id,
        include_children=False,
        project_dir=tmp_path,
        new_name="Mundo B",
    )
    assert dup_single.id != world.id
    assert dup_single.parent_id is None
    assert dup_single.name == "Mundo B"
    assert dup_single.children == []
    assert (tmp_path / dup_single.file).is_file()
    assert dup_single.file != world.file

    # Duplicação recursiva (com filhos)
    dup_tree = project.duplicate_map(
        world.id,
        include_children=True,
        project_dir=tmp_path,
    )
    assert dup_tree.id not in {world.id, dup_single.id}
    assert len(dup_tree.children) == 1
    dup_vila = dup_tree.children[0]
    assert dup_vila.id != vila.id
    assert dup_vila.parent_id == dup_tree.id
    assert (tmp_path / dup_tree.file).is_file()
    assert (tmp_path / dup_vila.file).is_file()

    # Garante independência dos arquivos JSON copiados
    loaded_copy = project.load_node_map(dup_single.id, tmp_path)
    assert loaded_copy.get_tile("ground", 0, 0) is not None


def test_remove_map_removes_subtree_and_optional_files(tmp_path: Path) -> None:
    project = Project.create_default("RPG", initial_map_name=None)
    world = project.create_map("Mundo", map_id="world")
    continent = project.create_map("Continente", parent_id=world.id, map_id="cont")
    vila = project.create_map("Vila", parent_id=continent.id, map_id="vila")
    other = project.create_map("Outro", map_id="other")

    for node in (world, continent, vila, other):
        project.save_node_map(node.id, HexMap(name=node.name), tmp_path)

    removed = project.remove_map(world.id, delete_files=True, project_dir=tmp_path)
    assert [n.id for n in removed] == [world.id, continent.id, vila.id]
    assert [n.id for n in project.list_maps()] == [other.id]
    assert project.get_node(other.id).order == 0

    assert not (tmp_path / world.file).exists()
    assert not (tmp_path / continent.file).exists()
    assert not (tmp_path / vila.file).exists()
    assert (tmp_path / other.file).is_file()


def test_move_map_reparent_promote_reorder_and_prevent_cycles() -> None:
    project = Project.create_default("RPG", initial_map_name=None)
    world = project.create_map("Mundo", map_id="world")
    cont = project.create_map("Continente", parent_id=world.id, map_id="cont")
    vila = project.create_map("Vila", parent_id=cont.id, map_id="vila")
    ilha = project.create_map("Ilha", map_id="ilha")
    deserto = project.create_map("Deserto", map_id="deserto")

    # Reordenar irmãos na raiz
    project.move_map(deserto.id, new_parent_id=None, order=0)
    assert [n.id for n in project.get_children(None)] == [deserto.id, world.id, ilha.id]
    assert [n.order for n in project.get_children(None)] == [0, 1, 2]

    # Mover nó para outro pai
    project.move_map(ilha.id, new_parent_id=world.id, order=0)
    assert project.get_node(ilha.id).parent_id == world.id
    assert [n.id for n in project.get_children(world.id)] == [ilha.id, cont.id]

    # Promover nó filho para raiz
    project.move_map(vila.id, new_parent_id=None, order=1)
    assert project.get_node(vila.id).parent_id is None
    assert [n.id for n in project.get_children(None)] == [deserto.id, vila.id, world.id]

    # Prevenção de ciclos: mover para si mesmo ou para descendente deve falhar sem corromper
    before = project.to_dict()
    with pytest.raises(ValueError):
        project.move_map(world.id, new_parent_id=world.id)
    assert project.to_dict() == before

    sub = project.create_map("Sub", parent_id=cont.id, map_id="sub")
    before_with_sub = project.to_dict()
    with pytest.raises(ValueError):
        project.move_map(world.id, new_parent_id=cont.id)
    assert project.to_dict() == before_with_sub

    with pytest.raises(ValueError):
        project.move_map(world.id, new_parent_id=sub.id)
    assert project.to_dict() == before_with_sub

    # parent_id inexistente
    with pytest.raises(KeyError):
        project.move_map(deserto.id, new_parent_id="inexistente")
    assert project.to_dict() == before_with_sub


def test_save_and_load_project_roundtrip_and_invalid_json(tmp_path: Path) -> None:
    project = Project.create_default("Aventura", initial_map_name=None)
    world = project.create_map("Mundo", map_id="world")
    project.create_map("Vila", parent_id=world.id, map_id="vila")

    # Salvando passando diretório
    saved_path = save_project(project, tmp_path)
    assert saved_path == tmp_path / "project.json"
    assert saved_path.is_file()

    # Carregando passando diretório e passando caminho direto do arquivo
    loaded_from_dir = load_project(tmp_path)
    loaded_from_file = load_project(saved_path)
    assert loaded_from_dir.to_dict() == project.to_dict()
    assert loaded_from_file.to_dict() == project.to_dict()

    # Rejeita project.json inválido no disco
    bad_file = tmp_path / "bad_project.json"
    bad_file.write_text(json.dumps({"schema_version": "1.0.0", "name": ""}), encoding="utf-8")
    with pytest.raises(jsonschema.ValidationError):
        load_project(bad_file)


@pytest.mark.parametrize(
    "bad_file",
    [
        "../outside.json",
        "maps/../secret.json",
        "/abs/maps/m1.json",
        "C:\\maps\\m1.json",
        "other/m1.json",
        "maps/m1.txt",
        "",
    ],
)
def test_rejects_unsafe_map_file_paths(bad_file: str) -> None:
    with pytest.raises(ValueError):
        MapNode(id="m1", name="Mapa", file=bad_file)


def test_integration_with_core_map_model(tmp_path: Path) -> None:
    project = Project.create_default("Integração")
    hex_map = HexMap(name="Mapa 001", width=6, height=5)
    hex_map.set_tile("ground", 1, 2, PlacedTile(tileset_id="terrain", tile_id="water"))

    map_path = project.save_node_map("map_001", hex_map, tmp_path)
    assert map_path == tmp_path / "maps" / "map_001.json"
    assert map_path.is_file()

    loaded = project.load_node_map("map_001", tmp_path)
    assert loaded.name == "Mapa 001"
    assert loaded.width == 6
    assert loaded.height == 5
    tile = loaded.get_tile("ground", 1, 2)
    assert tile is not None
    assert tile.tile_id == "water"
