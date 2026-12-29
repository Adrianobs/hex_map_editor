"""Helpers puros de domínio para transformação individual de elementos (scale e offset).

Módulo puro de domínio (sem dependências de GUI) que valida e aplica
alterações de ``scale``, ``offset_x`` e ``offset_y`` em ``PlacedTile``,
integrando-se de forma transacional ao ``UndoRedoStack``.
"""

from __future__ import annotations

import math
from dataclasses import replace

from core.hex_math import AxialCoord
from core.history import LayerTilesCommand, TileChange, UndoRedoStack
from core.map_model import MapLayer

MIN_TILE_SCALE: float = 0.25
MAX_TILE_SCALE: float = 4.0
DEFAULT_SCALE: float = 1.0
DEFAULT_OFFSET_X: float = 0.0
DEFAULT_OFFSET_Y: float = 0.0


def _ensure_finite_float(value: float, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} deve ser um número real.")
    result = float(value)
    if not math.isfinite(result):
        raise ValueError(f"{name} deve ser um número finito.")
    return result


def validate_transform(
    scale: float,
    offset_x: float,
    offset_y: float,
) -> tuple[float, float, float]:
    """Valida e normaliza ``(scale, offset_x, offset_y)`` conforme ``map.schema.json``."""
    norm_scale = _ensure_finite_float(scale, "scale")
    if not (MIN_TILE_SCALE <= norm_scale <= MAX_TILE_SCALE):
        raise ValueError(
            f"scale deve estar entre {MIN_TILE_SCALE} e {MAX_TILE_SCALE} (recebido: {norm_scale})."
        )
    norm_offset_x = _ensure_finite_float(offset_x, "offset_x")
    norm_offset_y = _ensure_finite_float(offset_y, "offset_y")
    return (norm_scale, norm_offset_x, norm_offset_y)


def apply_tile_transform(
    layer: MapLayer,
    coord: AxialCoord,
    *,
    scale: float,
    offset_x: float,
    offset_y: float,
    history: UndoRedoStack | None = None,
    label: str = "Transformar elemento",
) -> LayerTilesCommand | None:
    """Aplica ``(scale, offset_x, offset_y)`` ao tile em ``coord`` na ``layer``.

    - Levanta ``ValueError`` se os valores violarem os limites do schema.
    - Levanta ``PermissionError`` se ``layer.locked`` for ``True``.
    - Retorna ``None`` (*no-op*) se não houver tile em ``coord`` ou se os valores
      já forem idênticos aos atuais.
    - Quando ``history`` é fornecido:
      - Se houver uma transação ativa, atualiza o tile em memória e registra na
        transação para consolidação posterior em 1 única entrada.
      - Caso contrário, aplica e empilha 1 única entrada no ``UndoRedoStack``.
    """
    norm_scale, norm_offset_x, norm_offset_y = validate_transform(
        scale, offset_x, offset_y
    )
    if layer.locked:
        raise PermissionError(f"A camada {layer.id!r} está bloqueada (locked).")

    normalized_coord: AxialCoord = (int(coord[0]), int(coord[1]))
    before = layer.tiles.get(normalized_coord)
    if before is None:
        return None

    if (
        before.scale == norm_scale
        and before.offset_x == norm_offset_x
        and before.offset_y == norm_offset_y
    ):
        return None

    after = replace(
        before,
        scale=norm_scale,
        offset_x=norm_offset_x,
        offset_y=norm_offset_y,
    )
    command = LayerTilesCommand(
        layer_id=layer.id,
        changes={normalized_coord: TileChange(before=before, after=after)},
        label=label,
    )

    if history is not None:
        if history.in_transaction:
            layer.tiles[normalized_coord] = replace(after)
            history.record_tile_change(
                layer,
                normalized_coord[0],
                normalized_coord[1],
                before,
                after,
            )
        else:
            history.push(command, execute=True, target=layer)
    else:
        command.apply(layer)

    return command


def reset_tile_transform(
    layer: MapLayer,
    coord: AxialCoord,
    history: UndoRedoStack | None = None,
) -> LayerTilesCommand | None:
    """Restaura a transformação do tile em ``coord`` para ``(1.0, 0.0, 0.0)``."""
    return apply_tile_transform(
        layer,
        coord,
        scale=DEFAULT_SCALE,
        offset_x=DEFAULT_OFFSET_X,
        offset_y=DEFAULT_OFFSET_Y,
        history=history,
        label="Resetar transformação",
    )


__all__ = [
    "DEFAULT_OFFSET_X",
    "DEFAULT_OFFSET_Y",
    "DEFAULT_SCALE",
    "MAX_TILE_SCALE",
    "MIN_TILE_SCALE",
    "apply_tile_transform",
    "reset_tile_transform",
    "validate_transform",
]
