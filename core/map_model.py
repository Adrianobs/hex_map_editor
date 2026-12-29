"""Modelo de mapa hexagonal, camadas dinâmicas e persistência JSON validada."""

from __future__ import annotations

import json
from collections.abc import Sequence
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any, Literal

import jsonschema

SCHEMA_VERSION = "1.0.0"

Anchor = Literal["center", "bottom_center"]
AssetKind = Literal["autotile", "tile"]
MapOrientation = Literal["pointy_top", "flat_top"]

DEFAULT_LAYERS: tuple[dict[str, Any], ...] = (
    {
        "id": "ground",
        "name": "Chão",
        "z_index": 0,
        "anchor_default": "center",
    },
    {
        "id": "ground_decor",
        "name": "Decoração de Chão",
        "z_index": 1,
        "anchor_default": "center",
    },
    {
        "id": "objects",
        "name": "Objetos",
        "z_index": 2,
        "anchor_default": "bottom_center",
    },
    {
        "id": "overhead",
        "name": "Alados / Aéreo",
        "z_index": 3,
        "anchor_default": "center",
    },
)

SCHEMA_PATH = Path(__file__).resolve().parent.parent / "schemas" / "map.schema.json"


@lru_cache(maxsize=1)
def _load_map_schema() -> dict[str, Any]:
    """Carrega e faz cache do JSON Schema oficial do mapa."""
    with SCHEMA_PATH.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def validate_map_dict(data: dict[str, Any]) -> None:
    """Valida um dicionário de mapa contra ``schemas/map.schema.json``."""
    validator = jsonschema.Draft202012Validator(_load_map_schema())
    validator.validate(data)


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _parse_coord_key(key: str) -> tuple[int, int]:
    parts = key.split(",")
    if len(parts) != 2:
        raise ValueError(f"Chave de coordenada inválida: {key!r} (esperado 'q,r').")
    try:
        return int(parts[0].strip()), int(parts[1].strip())
    except ValueError as exc:
        raise ValueError(f"Coordenada não inteira em {key!r}.") from exc


@dataclass
class PlacedTile:
    """Instância de tile ou objeto posicionada em uma célula ``(q, r)``."""

    tileset_id: str
    tile_id: str
    autotile_mask: int | None = None
    scale: float = 1.0
    offset_x: float = 0.0
    offset_y: float = 0.0
    anchor: Anchor = "center"
    asset_kind: AssetKind | None = None
    asset_file: str | None = None
    tile_index: int | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.tileset_id, str) or not self.tileset_id:
            raise ValueError("tileset_id deve ser uma string não vazia.")
        if not isinstance(self.tile_id, str) or not self.tile_id:
            raise ValueError("tile_id deve ser uma string não vazia.")
        if self.autotile_mask is not None:
            if not _is_int(self.autotile_mask) or not (0 <= self.autotile_mask <= 63):
                raise ValueError("autotile_mask deve ser um inteiro entre 0 e 63.")
        if not (0.25 <= self.scale <= 4.0):
            raise ValueError("scale deve estar entre 0.25 e 4.0.")
        if self.anchor not in ("center", "bottom_center"):
            raise ValueError(f"anchor inválido: {self.anchor!r}.")
        if self.asset_kind is not None and self.asset_kind not in ("autotile", "tile"):
            raise ValueError(f"asset_kind inválido: {self.asset_kind!r}.")
        if self.asset_file is not None and (
            not isinstance(self.asset_file, str) or not self.asset_file
        ):
            raise ValueError("asset_file deve ser uma string não vazia quando informado.")
        if self.tile_index is not None:
            if not _is_int(self.tile_index) or self.tile_index < 0:
                raise ValueError("tile_index deve ser um inteiro >= 0.")

    def to_dict(self) -> dict[str, Any]:
        """Serializa a instância para dicionário compatível com o JSON Schema."""
        data: dict[str, Any] = {
            "tileset_id": self.tileset_id,
            "tile_id": self.tile_id,
            "scale": float(self.scale),
            "offset_x": float(self.offset_x),
            "offset_y": float(self.offset_y),
            "anchor": self.anchor,
        }
        if self.autotile_mask is not None:
            data["autotile_mask"] = self.autotile_mask
        if self.asset_kind is not None:
            data["asset_kind"] = self.asset_kind
        if self.asset_file is not None:
            data["asset_file"] = self.asset_file
        if self.tile_index is not None:
            data["tile_index"] = self.tile_index
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> PlacedTile:
        """Reconstrói uma instância ``PlacedTile`` a partir de um dicionário."""
        return cls(
            tileset_id=data["tileset_id"],
            tile_id=data["tile_id"],
            autotile_mask=data.get("autotile_mask"),
            scale=float(data.get("scale", 1.0)),
            offset_x=float(data.get("offset_x", 0.0)),
            offset_y=float(data.get("offset_y", 0.0)),
            anchor=data.get("anchor", "center"),
            asset_kind=data.get("asset_kind"),
            asset_file=data.get("asset_file"),
            tile_index=data.get("tile_index"),
        )


TileInstance = PlacedTile


@dataclass
class MapLayer:
    """Camada dinâmica de um mapa hexagonal."""

    id: str
    name: str
    visible: bool = True
    opacity: float = 1.0
    locked: bool = False
    z_index: int = 0
    tiles: dict[tuple[int, int], PlacedTile] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not isinstance(self.id, str) or not self.id:
            raise ValueError("id da camada deve ser uma string não vazia.")
        if not isinstance(self.name, str) or not self.name:
            raise ValueError("name da camada deve ser uma string não vazia.")
        if not (0.0 <= self.opacity <= 1.0):
            raise ValueError("opacity deve estar entre 0.0 e 1.0.")

    def to_dict(self) -> dict[str, Any]:
        """Serializa a camada com chaves de tiles no formato ``'q,r'``."""
        return {
            "id": self.id,
            "name": self.name,
            "visible": bool(self.visible),
            "opacity": float(self.opacity),
            "locked": bool(self.locked),
            "z_index": int(self.z_index),
            "tiles": {
                f"{q},{r}": tile.to_dict() for (q, r), tile in self.tiles.items()
            },
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> MapLayer:
        """Reconstrói uma camada a partir de um dicionário."""
        tiles = {
            _parse_coord_key(key): PlacedTile.from_dict(tile_data)
            for key, tile_data in data.get("tiles", {}).items()
        }
        return cls(
            id=data["id"],
            name=data["name"],
            visible=bool(data.get("visible", True)),
            opacity=float(data.get("opacity", 1.0)),
            locked=bool(data.get("locked", False)),
            z_index=int(data["z_index"]),
            tiles=tiles,
        )


def create_default_layers() -> list[MapLayer]:
    """Cria a lista inicial com as 4 camadas semânticas padrão."""
    return [
        MapLayer(
            id=spec["id"],
            name=spec["name"],
            visible=True,
            opacity=1.0,
            locked=False,
            z_index=spec["z_index"],
        )
        for spec in DEFAULT_LAYERS
    ]


@dataclass
class HexMap:
    """Documento de mapa hexagonal com suporte a N camadas dinâmicas."""

    schema_version: str = SCHEMA_VERSION
    name: str = "Novo Mapa"
    width: int = 16
    height: int = 16
    hex_size: float = 32.0
    iso_y_scale: float = 0.7
    orientation: MapOrientation = "pointy_top"
    layers: list[MapLayer] = field(default_factory=create_default_layers)
    tilesets: list[dict[str, Any]] = field(default_factory=list)

    def __post_init__(self) -> None:
        if not isinstance(self.name, str) or not self.name:
            raise ValueError("name do mapa deve ser uma string não vazia.")
        if not _is_int(self.width) or self.width < 1:
            raise ValueError("width deve ser um inteiro >= 1.")
        if not _is_int(self.height) or self.height < 1:
            raise ValueError("height deve ser um inteiro >= 1.")
        if self.hex_size <= 0:
            raise ValueError("hex_size deve ser maior que 0.")
        if not (0.0 < self.iso_y_scale <= 1.0):
            raise ValueError("iso_y_scale deve estar no intervalo (0.0, 1.0].")
        if self.orientation not in ("pointy_top", "flat_top"):
            raise ValueError(f"orientation inválida: {self.orientation!r}.")
        seen_ids: set[str] = set()
        for layer in self.layers:
            if layer.id in seen_ids:
                raise ValueError(f"id de camada duplicado: {layer.id!r}.")
            seen_ids.add(layer.id)

    @classmethod
    def create_default(
        cls,
        name: str = "Novo Mapa",
        width: int = 16,
        height: int = 16,
        hex_size: float = 32.0,
        iso_y_scale: float = 0.7,
        orientation: MapOrientation = "pointy_top",
    ) -> HexMap:
        """Cria um novo mapa já inicializado com as 4 camadas padrão."""
        return cls(
            schema_version=SCHEMA_VERSION,
            name=name,
            width=width,
            height=height,
            hex_size=hex_size,
            iso_y_scale=iso_y_scale,
            orientation=orientation,
            layers=create_default_layers(),
            tilesets=[],
        )

    @classmethod
    def create(
        cls,
        name: str = "Novo Mapa",
        width: int = 16,
        height: int = 16,
        hex_size: float = 32.0,
        iso_y_scale: float = 0.7,
        orientation: MapOrientation = "pointy_top",
    ) -> HexMap:
        """Alias para ``create_default``."""
        return cls.create_default(
            name=name,
            width=width,
            height=height,
            hex_size=hex_size,
            iso_y_scale=iso_y_scale,
            orientation=orientation,
        )

    def _reindex_layers(self) -> None:
        for idx, layer in enumerate(self.layers):
            layer.z_index = idx

    def _require_layer(self, layer_id: str) -> MapLayer:
        layer = self.get_layer(layer_id)
        if layer is None:
            raise KeyError(f"Camada não encontrada: {layer_id!r}.")
        return layer

    def get_layer(self, layer_id: str) -> MapLayer | None:
        """Busca uma camada pelo ``id`` ou retorna ``None``."""
        for layer in self.layers:
            if layer.id == layer_id:
                return layer
        return None

    def add_layer(
        self,
        layer_id: str,
        name: str,
        *,
        visible: bool = True,
        opacity: float = 1.0,
        locked: bool = False,
        index: int | None = None,
    ) -> MapLayer:
        """Adiciona uma nova camada com ``id`` único e reindexa ``z_index``."""
        if self.get_layer(layer_id) is not None:
            raise ValueError(f"Já existe uma camada com id {layer_id!r}.")
        layer = MapLayer(
            id=layer_id,
            name=name,
            visible=visible,
            opacity=opacity,
            locked=locked,
            z_index=len(self.layers),
        )
        if index is None:
            self.layers.append(layer)
        else:
            if index < 0 or index > len(self.layers):
                raise IndexError(f"Índice de inserção fora da faixa: {index}.")
            self.layers.insert(index, layer)
        self._reindex_layers()
        return layer

    def remove_layer(self, layer_id: str) -> MapLayer:
        """Remove uma camada pelo ``id`` e reindexa ``z_index``."""
        for idx, layer in enumerate(self.layers):
            if layer.id == layer_id:
                removed = self.layers.pop(idx)
                self._reindex_layers()
                return removed
        raise KeyError(f"Camada não encontrada: {layer_id!r}.")

    def rename_layer(self, layer_id: str, new_name: str) -> MapLayer:
        """Renomeia uma camada existente."""
        if not isinstance(new_name, str) or not new_name:
            raise ValueError("new_name deve ser uma string não vazia.")
        layer = self._require_layer(layer_id)
        layer.name = new_name
        return layer

    def reorder_layers(self, layer_ids: Sequence[str]) -> None:
        """Reordena todas as camadas conforme ``layer_ids`` e atualiza ``z_index``."""
        current_ids = {layer.id for layer in self.layers}
        if len(layer_ids) != len(self.layers) or set(layer_ids) != current_ids:
            raise ValueError(
                "layer_ids deve conter exatamente todos os ids de camadas existentes."
            )
        by_id = {layer.id: layer for layer in self.layers}
        self.layers = [by_id[layer_id] for layer_id in layer_ids]
        self._reindex_layers()

    def move_layer(self, layer_id: str, new_index: int) -> None:
        """Move uma camada para ``new_index`` e atualiza ``z_index``."""
        if new_index < 0 or new_index >= len(self.layers):
            raise IndexError(f"Índice de destino fora da faixa: {new_index}.")
        current_idx = next(
            (idx for idx, layer in enumerate(self.layers) if layer.id == layer_id),
            None,
        )
        if current_idx is None:
            raise KeyError(f"Camada não encontrada: {layer_id!r}.")
        layer = self.layers.pop(current_idx)
        self.layers.insert(new_index, layer)
        self._reindex_layers()

    def get_tile(self, layer_id: str, q: int, r: int) -> PlacedTile | None:
        """Retorna o tile em ``(q, r)`` na camada especificada, ou ``None``."""
        layer = self._require_layer(layer_id)
        return layer.tiles.get((q, r))

    def set_tile(self, layer_id: str, q: int, r: int, tile: PlacedTile) -> None:
        """Define ou substitui o tile em ``(q, r)``, respeitando ``locked``."""
        layer = self._require_layer(layer_id)
        if layer.locked:
            raise PermissionError(f"A camada {layer_id!r} está bloqueada (locked).")
        layer.tiles[(q, r)] = tile

    def remove_tile(self, layer_id: str, q: int, r: int) -> PlacedTile | None:
        """Remove o tile em ``(q, r)``, respeitando ``locked``."""
        layer = self._require_layer(layer_id)
        if layer.locked:
            raise PermissionError(f"A camada {layer_id!r} está bloqueada (locked).")
        return layer.tiles.pop((q, r), None)

    def to_dict(self) -> dict[str, Any]:
        """Serializa o mapa para dicionário compatível com ``schemas/map.schema.json``."""
        return {
            "schema_version": self.schema_version,
            "name": self.name,
            "width": int(self.width),
            "height": int(self.height),
            "hex_size": float(self.hex_size),
            "iso_y_scale": float(self.iso_y_scale),
            "orientation": self.orientation,
            "layers": [layer.to_dict() for layer in self.layers],
            "tilesets": list(self.tilesets),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> HexMap:
        """Valida ``data`` contra o JSON Schema e reconstrói ``HexMap``."""
        validate_map_dict(data)
        layers = [MapLayer.from_dict(item) for item in data["layers"]]
        return cls(
            schema_version=data["schema_version"],
            name=data["name"],
            width=int(data["width"]),
            height=int(data["height"]),
            hex_size=float(data["hex_size"]),
            iso_y_scale=float(data["iso_y_scale"]),
            orientation=data["orientation"],
            layers=layers,
            tilesets=list(data.get("tilesets", [])),
        )


def save_map(hex_map: HexMap, path: str | Path) -> Path:
    """Valida e grava o mapa em JSON UTF-8 formatado."""
    data = hex_map.to_dict()
    validate_map_dict(data)
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(
        json.dumps(data, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return target


def load_map(path: str | Path) -> HexMap:
    """Carrega um arquivo JSON UTF-8, valida contra o schema e retorna ``HexMap``."""
    source = Path(path)
    data = json.loads(source.read_text(encoding="utf-8"))
    return HexMap.from_dict(data)
