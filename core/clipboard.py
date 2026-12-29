"""Área de transferência interna para copiar e colar regiões de mapas hexagonais.

Módulo puro de domínio (sem dependências de GUI) que armazena recortes de
células com coordenadas relativas ``(dq, dr)``, preserva todos os atributos
de ``PlacedTile`` via cópia defensiva, aplica clipping nos limites do mapa,
respeita ``layer.locked`` e consolida a colagem em 1 única entrada no
``UndoRedoStack`` com recálculo único de autotiles em lote.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, replace

from core.hex_math import AxialCoord
from core.history import LayerTilesCommand, TileChange, UndoRedoStack
from core.map_model import HexMap, MapLayer, PlacedTile


@dataclass(frozen=True)
class ClipboardItem:
    """Tile copiado com deslocamento relativo ``(dq, dr)`` à âncora da seleção."""

    dq: int
    dr: int
    tile: PlacedTile

    def __post_init__(self) -> None:
        object.__setattr__(self, "dq", int(self.dq))
        object.__setattr__(self, "dr", int(self.dr))
        object.__setattr__(self, "tile", replace(self.tile))


CopiedTile = ClipboardItem


def _build_paste_command_for_layer(
    items: tuple[ClipboardItem, ...],
    layer: MapLayer,
    target_q: int,
    target_r: int,
    map_width: int,
    map_height: int,
    label: str = "Colar região",
) -> LayerTilesCommand:
    """Constrói um único ``LayerTilesCommand`` para colar ``items`` em ``layer``."""
    if layer.locked or not items:
        return LayerTilesCommand(layer_id=layer.id, changes={}, label=label)

    changes: dict[AxialCoord, TileChange] = {}
    for item in items:
        dest_q = int(target_q) + item.dq
        dest_r = int(target_r) + item.dr
        if not (0 <= dest_q < map_width and 0 <= dest_r < map_height):
            continue
        coord: AxialCoord = (dest_q, dest_r)
        before = layer.tiles.get(coord)
        after = replace(item.tile)
        changes[coord] = TileChange(before=before, after=after)

    return LayerTilesCommand(layer_id=layer.id, changes=changes, label=label)


class TileClipboard:
    """Área de transferência interna de recortes de tiles hexagonais."""

    def __init__(
        self,
        items: Iterable[ClipboardItem] = (),
        *,
        source_layer_id: str | None = None,
    ) -> None:
        self._items: tuple[ClipboardItem, ...] = tuple(
            ClipboardItem(item.dq, item.dr, item.tile) for item in items
        )
        self._source_layer_id: str | None = source_layer_id

    @property
    def items(self) -> tuple[ClipboardItem, ...]:
        """Retorna cópias defensivas dos itens armazenados no clipboard."""
        return tuple(ClipboardItem(item.dq, item.dr, item.tile) for item in self._items)

    @property
    def source_layer_id(self) -> str | None:
        """Identificador da camada de origem da última cópia, se houver."""
        return self._source_layer_id

    @property
    def is_empty(self) -> bool:
        """Indica se o clipboard não possui nenhum tile copiado."""
        return len(self._items) == 0

    def __len__(self) -> int:
        return len(self._items)

    def clear(self) -> None:
        """Esvazia o conteúdo do clipboard interno."""
        self._items = ()
        self._source_layer_id = None

    def copy_region(
        self,
        layer: MapLayer,
        coords: Iterable[AxialCoord],
        anchor: AxialCoord | None = None,
    ) -> int:
        """Copia os tiles existentes em ``layer`` dentro de ``coords``.

        Células vazias são ignoradas. Quando ``anchor`` não é informado, usa
        o canto superior esquerdo ``(min_q, min_r)`` entre as células copiadas.
        Retorna a quantidade de tiles copiados.
        """
        unique_coords = sorted(
            {
                (int(q), int(r))
                for q, r in coords
                if (int(q), int(r)) in layer.tiles
            },
            key=lambda coord: (coord[1], coord[0]),
        )
        if not unique_coords:
            self._items = ()
            self._source_layer_id = layer.id
            return 0

        if anchor is None:
            anchor_q = min(q for q, _ in unique_coords)
            anchor_r = min(r for _, r in unique_coords)
        else:
            anchor_q, anchor_r = int(anchor[0]), int(anchor[1])

        copied: list[ClipboardItem] = []
        for q, r in unique_coords:
            tile = layer.tiles[(q, r)]
            copied.append(
                ClipboardItem(
                    dq=q - anchor_q,
                    dr=r - anchor_r,
                    tile=replace(tile),
                )
            )

        self._items = tuple(copied)
        self._source_layer_id = layer.id
        return len(self._items)

    def preview_targets(
        self,
        target_anchor: AxialCoord,
    ) -> list[tuple[AxialCoord, PlacedTile]]:
        """Retorna ``((q, r), tile_copy)`` deslocados para ``target_anchor``."""
        target_q, target_r = int(target_anchor[0]), int(target_anchor[1])
        return [
            ((target_q + item.dq, target_r + item.dr), replace(item.tile))
            for item in self._items
        ]

    def build_paste_command(
        self,
        map_data: HexMap,
        layer_id: str,
        target_anchor: AxialCoord,
        label: str = "Colar região",
    ) -> LayerTilesCommand:
        """Constrói um único ``LayerTilesCommand`` para colar na camada ``layer_id``."""
        layer = map_data.get_layer(layer_id)
        if layer is None:
            raise KeyError(f"Camada não encontrada: {layer_id!r}.")
        return _build_paste_command_for_layer(
            self._items,
            layer,
            int(target_anchor[0]),
            int(target_anchor[1]),
            map_data.width,
            map_data.height,
            label=label,
        )

    def paste_region(
        self,
        map_data: HexMap,
        layer_id: str,
        target_anchor: AxialCoord,
        history: UndoRedoStack | None = None,
        label: str = "Colar região",
    ) -> dict[AxialCoord, int]:
        """Cola os tiles na camada ``layer_id`` em lote único.

        Respeita ``layer.locked``, ignora células fora dos limites do mapa,
        recalcula autotiles uma única vez via ``update_region_and_borders`` e
        grava exatamente 1 entrada em ``history`` quando informado.
        """
        layer = map_data.get_layer(layer_id)
        if layer is None:
            raise KeyError(f"Camada não encontrada: {layer_id!r}.")
        if layer.locked or self.is_empty:
            return {}

        command = self.build_paste_command(
            map_data,
            layer_id,
            target_anchor,
            label=label,
        )
        if command.is_empty:
            return {}

        updated = command.apply(map_data)
        if history is not None:
            history.push(command, execute=False, target=map_data)
        return updated


RegionClipboard = TileClipboard


def copy_region(
    layer: MapLayer,
    coords: Iterable[AxialCoord],
    anchor: AxialCoord | None = None,
) -> TileClipboard:
    """Cria e retorna um ``TileClipboard`` com os tiles existentes em ``coords``."""
    clipboard = TileClipboard()
    clipboard.copy_region(layer, coords, anchor=anchor)
    return clipboard


def paste_region(
    layer: MapLayer,
    clipboard: TileClipboard,
    target_q: int,
    target_r: int,
    map_width: int,
    map_height: int,
    history_stack: UndoRedoStack | None = None,
    *,
    label: str = "Colar região",
) -> dict[AxialCoord, int]:
    """Cola ``clipboard`` diretamente em ``layer`` respeitando limites e ``locked``."""
    if layer.locked or clipboard.is_empty:
        return {}

    command = _build_paste_command_for_layer(
        clipboard.items,
        layer,
        int(target_q),
        int(target_r),
        int(map_width),
        int(map_height),
        label=label,
    )
    if command.is_empty:
        return {}

    updated = command.apply(layer)
    if history_stack is not None:
        history_stack.push(command, execute=False, target=layer)
    return updated


__all__ = [
    "ClipboardItem",
    "CopiedTile",
    "RegionClipboard",
    "TileClipboard",
    "copy_region",
    "paste_region",
]
