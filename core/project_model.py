"""Modelo de projeto com árvore hierárquica de mapas e persistência JSON validada."""

from __future__ import annotations

import json
import shutil
from collections.abc import Iterator
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Any

import jsonschema

from core.map_model import HexMap, load_map, save_map

PROJECT_SCHEMA_VERSION = "1.0.0"
PROJECT_FILENAME = "project.json"
MAPS_DIRNAME = "maps"

PROJECT_SCHEMA_PATH = (
    Path(__file__).resolve().parent.parent / "schemas" / "project.schema.json"
)


@lru_cache(maxsize=1)
def _load_project_schema() -> dict[str, Any]:
    """Carrega e faz cache do JSON Schema oficial do projeto."""
    with PROJECT_SCHEMA_PATH.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def validate_project_dict(data: dict[str, Any]) -> None:
    """Valida um dicionário de projeto contra ``schemas/project.schema.json``."""
    validator = jsonschema.Draft202012Validator(_load_project_schema())
    validator.validate(data)


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _validate_relative_map_file(file_path: str) -> str:
    """Valida que o caminho do arquivo de mapa é relativo e seguro dentro de ``maps/``."""
    if not isinstance(file_path, str) or not file_path.strip():
        raise ValueError("file deve ser uma string não vazia.")

    if PurePosixPath(file_path).is_absolute() or PureWindowsPath(file_path).is_absolute():
        raise ValueError(f"Caminho absoluto não permitido para mapa: {file_path!r}.")

    normalized = file_path.replace("\\", "/")
    parts = normalized.split("/")
    if any(part in ("", ".", "..") for part in parts):
        raise ValueError(
            f"Caminho relativo inválido ou com path traversal: {file_path!r}."
        )

    if len(parts) < 2 or parts[0] != MAPS_DIRNAME:
        raise ValueError(
            f"Arquivo de mapa deve estar dentro de '{MAPS_DIRNAME}/': {file_path!r}."
        )

    if not parts[-1].endswith(".json") or parts[-1] == ".json":
        raise ValueError(
            f"Arquivo de mapa deve ter extensão '.json': {file_path!r}."
        )

    return "/".join(parts)


def _normalize_orders(nodes: list[MapNode]) -> None:
    """Normaliza o campo ``order`` de uma lista de irmãos para ``0..n-1``."""
    for idx, node in enumerate(nodes):
        node.order = idx


@dataclass
class MapNode:
    """Nó da árvore hierárquica de mapas de um projeto."""

    id: str
    name: str
    file: str
    parent_id: str | None = None
    children: list[MapNode] = field(default_factory=list)
    order: int = 0

    def __post_init__(self) -> None:
        if not isinstance(self.id, str) or not self.id.strip():
            raise ValueError("id do mapa deve ser uma string não vazia.")
        if not isinstance(self.name, str) or not self.name.strip():
            raise ValueError("name do mapa deve ser uma string não vazia.")
        self.file = _validate_relative_map_file(self.file)
        if self.parent_id is not None and (
            not isinstance(self.parent_id, str) or not self.parent_id.strip()
        ):
            raise ValueError("parent_id deve ser None ou string não vazia.")
        if not _is_int(self.order) or self.order < 0:
            raise ValueError("order deve ser um inteiro >= 0.")

    def to_dict(self) -> dict[str, Any]:
        """Serializa o nó e seus filhos ordenados para dicionário compatível com o schema."""
        ordered_children = sorted(self.children, key=lambda child: child.order)
        return {
            "id": self.id,
            "name": self.name,
            "file": self.file,
            "parent_id": self.parent_id,
            "children": [child.to_dict() for child in ordered_children],
            "order": self.order,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> MapNode:
        """Reconstrói um ``MapNode`` a partir de um dicionário validado."""
        raw_children = data.get("children", [])
        children: list[MapNode] = []
        for item in raw_children:
            if isinstance(item, dict):
                children.append(cls.from_dict(item))
        children.sort(key=lambda child: child.order)
        return cls(
            id=data["id"],
            name=data["name"],
            file=data["file"],
            parent_id=data["parent_id"],
            children=children,
            order=data["order"],
        )


@dataclass
class Project:
    """Projeto contendo metadados e a árvore hierárquica de mapas."""

    name: str
    maps: list[MapNode] = field(default_factory=list)
    schema_version: str = PROJECT_SCHEMA_VERSION

    def __post_init__(self) -> None:
        if not isinstance(self.name, str) or not self.name.strip():
            raise ValueError("name do projeto deve ser uma string não vazia.")
        if not isinstance(self.schema_version, str) or not self.schema_version.strip():
            raise ValueError("schema_version deve ser uma string não vazia.")
        self._validate_unique_ids()

    def _validate_unique_ids(self) -> None:
        seen: set[str] = set()
        for node in self.iter_tree():
            if node.id in seen:
                raise ValueError(f"ID de mapa duplicado no projeto: {node.id!r}.")
            seen.add(node.id)

    @classmethod
    def create_default(
        cls,
        name: str = "Novo Projeto",
        *,
        initial_map_name: str | None = "Mapa 001",
        initial_map_id: str = "map_001",
    ) -> Project:
        """Cria um projeto válido com um mapa inicial raiz opcional."""
        project = cls(name=name)
        if initial_map_name is not None:
            project.create_map(initial_map_name, map_id=initial_map_id)
        return project

    def _collect_ids(self) -> set[str]:
        return {node.id for node in self.iter_tree()}

    def _generate_map_id(self, prefix: str = "map") -> str:
        existing = self._collect_ids()
        counter = 1
        while True:
            candidate = f"{prefix}_{counter:03d}"
            if candidate not in existing:
                return candidate
            counter += 1

    def _siblings_list(self, parent_id: str | None) -> list[MapNode]:
        if parent_id is None:
            return self.maps
        return self.get_node(parent_id).children

    def get_node(self, map_id: str) -> MapNode:
        """Retorna o ``MapNode`` correspondente a ``map_id`` ou levanta ``KeyError``."""
        for node in self.iter_tree():
            if node.id == map_id:
                return node
        raise KeyError(f"Mapa não encontrado: {map_id!r}.")

    def get_children(self, parent_id: str | None = None) -> list[MapNode]:
        """Retorna os filhos diretos de ``parent_id`` (ou nós raiz se ``None``) ordenados."""
        siblings = self._siblings_list(parent_id)
        return sorted(siblings, key=lambda node: node.order)

    def iter_tree(self) -> Iterator[MapNode]:
        """Itera sobre todos os nós da árvore em pré-ordem respeitando ``order``."""

        def _walk(nodes: list[MapNode]) -> Iterator[MapNode]:
            for node in sorted(nodes, key=lambda item: item.order):
                yield node
                yield from _walk(node.children)

        yield from _walk(self.maps)

    def iter_maps_preorder(self) -> Iterator[MapNode]:
        """Alias explícito para ``iter_tree`` em pré-ordem."""
        return self.iter_tree()

    def list_maps(self) -> list[MapNode]:
        """Lista todos os mapas do projeto em pré-ordem."""
        return list(self.iter_tree())

    def get_map_path(self, map_id: str, separator: str = " > ") -> str:
        """Retorna o caminho hierárquico completo do mapa (ex.: ``World > Continente > Vila``)."""
        names: list[str] = []
        current: MapNode | None = self.get_node(map_id)
        visited: set[str] = set()
        while current is not None:
            if current.id in visited:
                raise ValueError(f"Ciclo detectado na hierarquia ao resolver {map_id!r}.")
            visited.add(current.id)
            names.append(current.name)
            current = (
                self.get_node(current.parent_id)
                if current.parent_id is not None
                else None
            )
        names.reverse()
        return separator.join(names)

    def _descendant_ids(self, node: MapNode) -> set[str]:
        descendants: set[str] = set()
        stack = list(node.children)
        while stack:
            current = stack.pop()
            descendants.add(current.id)
            stack.extend(current.children)
        return descendants

    def create_map(
        self,
        name: str,
        *,
        parent_id: str | None = None,
        map_id: str | None = None,
        order: int | None = None,
        file: str | None = None,
    ) -> MapNode:
        """Cria um novo nó na árvore (raiz ou filho de ``parent_id``) e normaliza irmãos."""
        if not isinstance(name, str) or not name.strip():
            raise ValueError("name do mapa deve ser uma string não vazia.")

        siblings = self._siblings_list(parent_id)

        resolved_id = map_id if map_id is not None else self._generate_map_id()
        if resolved_id in self._collect_ids():
            raise ValueError(f"Já existe um mapa com id {resolved_id!r}.")

        if order is not None and (not _is_int(order) or order < 0):
            raise ValueError("order deve ser um inteiro >= 0.")

        resolved_file = file if file is not None else f"{MAPS_DIRNAME}/{resolved_id}.json"
        node = MapNode(
            id=resolved_id,
            name=name,
            file=resolved_file,
            parent_id=parent_id,
            children=[],
            order=0,
        )

        siblings.sort(key=lambda item: item.order)
        if order is None or order >= len(siblings):
            siblings.append(node)
        else:
            siblings.insert(order, node)
        _normalize_orders(siblings)
        return node

    def rename_map(self, map_id: str, new_name: str) -> MapNode:
        """Renomeia um mapa existente validando nome não vazio."""
        if not isinstance(new_name, str) or not new_name.strip():
            raise ValueError("new_name deve ser uma string não vazia.")
        node = self.get_node(map_id)
        node.name = new_name
        return node

    def duplicate_map(
        self,
        map_id: str,
        *,
        include_children: bool = False,
        project_dir: str | Path | None = None,
        new_name: str | None = None,
    ) -> MapNode:
        """Duplica um mapa (e opcionalmente sua subárvore) com novos IDs e arquivos em ``maps/``."""
        source = self.get_node(map_id)
        if new_name is not None and (not isinstance(new_name, str) or not new_name.strip()):
            raise ValueError("new_name deve ser uma string não vazia.")

        used_ids = self._collect_ids()
        file_copies: list[tuple[str, str]] = []

        def _next_id() -> str:
            counter = 1
            while True:
                candidate = f"map_{counter:03d}"
                if candidate not in used_ids:
                    used_ids.add(candidate)
                    return candidate
                counter += 1

        def _clone(
            orig: MapNode,
            parent_id: str | None,
            override_name: str | None = None,
        ) -> MapNode:
            cloned_id = _next_id()
            cloned_file = f"{MAPS_DIRNAME}/{cloned_id}.json"
            file_copies.append((orig.file, cloned_file))
            cloned_children: list[MapNode] = []
            if include_children:
                for child in sorted(orig.children, key=lambda item: item.order):
                    cloned_children.append(_clone(child, cloned_id))
            _normalize_orders(cloned_children)
            return MapNode(
                id=cloned_id,
                name=override_name if override_name is not None else orig.name,
                file=cloned_file,
                parent_id=parent_id,
                children=cloned_children,
                order=0,
            )

        root_name = new_name if new_name is not None else f"{source.name} (Cópia)"
        cloned_root = _clone(source, source.parent_id, override_name=root_name)

        siblings = self._siblings_list(source.parent_id)
        siblings.sort(key=lambda item: item.order)
        insert_idx = next(
            idx + 1 for idx, item in enumerate(siblings) if item.id == source.id
        )
        siblings.insert(insert_idx, cloned_root)
        _normalize_orders(siblings)

        if project_dir is not None:
            base_dir = Path(project_dir)
            for src_rel, dst_rel in file_copies:
                src_path = base_dir / src_rel
                dst_path = base_dir / dst_rel
                if src_path.is_file():
                    dst_path.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(src_path, dst_path)

        return cloned_root

    def remove_map(
        self,
        map_id: str,
        *,
        delete_files: bool = False,
        project_dir: str | Path | None = None,
    ) -> list[MapNode]:
        """Remove o mapa e toda a sua subárvore descendente."""
        target = self.get_node(map_id)
        removed: list[MapNode] = []

        def _collect_subtree(node: MapNode) -> None:
            removed.append(node)
            for child in sorted(node.children, key=lambda item: item.order):
                _collect_subtree(child)

        _collect_subtree(target)

        siblings = self._siblings_list(target.parent_id)
        siblings.sort(key=lambda item: item.order)
        siblings[:] = [item for item in siblings if item.id != target.id]
        _normalize_orders(siblings)

        if delete_files and project_dir is not None:
            base_dir = Path(project_dir)
            for node in removed:
                file_path = base_dir / node.file
                if file_path.is_file():
                    file_path.unlink()

        return removed

    def move_map(
        self,
        map_id: str,
        new_parent_id: str | None = None,
        order: int | None = None,
    ) -> MapNode:
        """Move, aninha ou reordena um mapa prevenindo ciclos e mantendo ``order`` consistente."""
        node = self.get_node(map_id)

        if order is not None and (not _is_int(order) or order < 0):
            raise ValueError("order deve ser um inteiro >= 0.")

        if new_parent_id is not None:
            if new_parent_id == map_id:
                raise ValueError(
                    f"Não é permitido mover o mapa {map_id!r} para dentro de si mesmo."
                )
            # Valida existência antes de qualquer mutação na árvore
            self.get_node(new_parent_id)
            if new_parent_id in self._descendant_ids(node):
                raise ValueError(
                    f"Não é permitido mover o mapa {map_id!r} para dentro de "
                    f"seu descendente {new_parent_id!r}."
                )

        old_siblings = self._siblings_list(node.parent_id)
        old_siblings.sort(key=lambda item: item.order)
        old_siblings[:] = [item for item in old_siblings if item.id != node.id]
        _normalize_orders(old_siblings)

        node.parent_id = new_parent_id
        new_siblings = self._siblings_list(new_parent_id)
        new_siblings.sort(key=lambda item: item.order)
        if order is None or order >= len(new_siblings):
            new_siblings.append(node)
        else:
            new_siblings.insert(order, node)
        _normalize_orders(new_siblings)
        return node

    def resolve_map_file(self, map_id: str, project_dir: str | Path) -> Path:
        """Retorna o caminho absoluto/resolvido do arquivo JSON de um mapa no projeto."""
        node = self.get_node(map_id)
        return Path(project_dir) / node.file

    def save_node_map(
        self,
        map_id: str,
        hex_map: HexMap,
        project_dir: str | Path,
    ) -> Path:
        """Salva um ``HexMap`` no arquivo do nó usando ``core.map_model.save_map``."""
        target = self.resolve_map_file(map_id, project_dir)
        save_map(hex_map, target)
        return target

    def load_node_map(self, map_id: str, project_dir: str | Path) -> HexMap:
        """Carrega o ``HexMap`` associado ao nó usando ``core.map_model.load_map``."""
        target = self.resolve_map_file(map_id, project_dir)
        return load_map(target)

    def to_dict(self) -> dict[str, Any]:
        """Serializa o projeto para dicionário compatível com ``schemas/project.schema.json``."""
        ordered_roots = sorted(self.maps, key=lambda node: node.order)
        return {
            "schema_version": self.schema_version,
            "name": self.name,
            "maps": [node.to_dict() for node in ordered_roots],
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Project:
        """Valida ``data`` contra o JSON Schema e reconstrói o ``Project``."""
        validate_project_dict(data)
        raw_maps = data["maps"]
        roots: list[MapNode] = [MapNode.from_dict(item) for item in raw_maps]
        roots.sort(key=lambda node: node.order)
        return cls(
            name=data["name"],
            maps=roots,
            schema_version=data["schema_version"],
        )


def _resolve_project_file(path: str | Path) -> Path:
    target = Path(path)
    if target.suffix.lower() == ".json":
        return target
    return target / PROJECT_FILENAME


def save_project(project: Project, path: str | Path) -> Path:
    """Valida e salva ``project`` em ``project.json`` (aceita diretório ou arquivo)."""
    data = project.to_dict()
    validate_project_dict(data)
    target = _resolve_project_file(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2, ensure_ascii=False)
        fh.write("\n")
    return target


def load_project(path: str | Path) -> Project:
    """Carrega e valida um ``Project`` a partir de diretório ou arquivo ``project.json``."""
    target = _resolve_project_file(path)
    with target.open("r", encoding="utf-8") as fh:
        data = json.load(fh)
    return Project.from_dict(data)
