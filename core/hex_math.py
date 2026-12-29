"""Geometria hexagonal axial e projeção levemente isométrica.

Módulo puro de domínio (sem dependências de GUI) para conversões entre
coordenadas axiais ``(q, r)`` e coordenadas de pixel ``(x, y)`` com achatamento
vertical configurável (``iso_y_scale``), arredondamento cúbico, vizinhança
determinística de 6 direções, distância hexagonal e vértices do polígono.
"""

from __future__ import annotations

import math
from typing import Literal

DEFAULT_ISO_Y_SCALE: float = 0.70
MIN_SUGGESTED_ISO_Y_SCALE: float = 0.65
MAX_SUGGESTED_ISO_Y_SCALE: float = 0.75

Orientation = Literal["pointy_top", "flat_top"]
AxialCoord = tuple[int, int]
PixelPoint = tuple[float, float]

# Ordem determinística dos 6 vizinhos diretos (compatível com bits 0..5 de autotile):
# 0: Leste (1, 0), 1: Nordeste (1, -1), 2: Noroeste (0, -1),
# 3: Oeste (-1, 0), 4: Sudoeste (-1, 1), 5: Sudeste (0, 1).
HEX_DIRECTIONS: tuple[AxialCoord, ...] = (
    (1, 0),
    (1, -1),
    (0, -1),
    (-1, 0),
    (-1, 1),
    (0, 1),
)

_SQRT3: float = math.sqrt(3.0)
_VALID_ORIENTATIONS: frozenset[str] = frozenset({"pointy_top", "flat_top"})


def _validate_hex_size(hex_size: float) -> None:
    if isinstance(hex_size, bool) or not math.isfinite(hex_size) or hex_size <= 0.0:
        raise ValueError(f"hex_size deve ser um número finito > 0, recebido: {hex_size!r}")


def _validate_iso_y_scale(iso_y_scale: float) -> None:
    if (
        isinstance(iso_y_scale, bool)
        or not math.isfinite(iso_y_scale)
        or not (0.0 < iso_y_scale <= 1.0)
    ):
        raise ValueError(
            f"iso_y_scale deve ser um número finito no intervalo (0.0, 1.0], "
            f"recebido: {iso_y_scale!r}"
        )


def _validate_orientation(orientation: str) -> None:
    if orientation not in _VALID_ORIENTATIONS:
        raise ValueError(
            f"orientation deve ser 'pointy_top' ou 'flat_top', recebido: {orientation!r}"
        )


def hex_to_pixel(
    q: int,
    r: int,
    hex_size: float,
    iso_y_scale: float = DEFAULT_ISO_Y_SCALE,
    orientation: Orientation = "pointy_top",
) -> PixelPoint:
    """Converte coordenada axial ``(q, r)`` para pixel ``(x, y)`` com achatamento em Y."""
    _validate_hex_size(hex_size)
    _validate_iso_y_scale(iso_y_scale)
    _validate_orientation(orientation)

    if orientation == "pointy_top":
        x = hex_size * (_SQRT3 * q + (_SQRT3 / 2.0) * r)
        y = hex_size * (1.5 * r) * iso_y_scale
    else:
        x = hex_size * (1.5 * q)
        y = hex_size * ((_SQRT3 / 2.0) * q + _SQRT3 * r) * iso_y_scale

    return (float(x), float(y))


def cube_round(q: float, r: float) -> AxialCoord:
    """Arredonda coordenadas axiais fracionárias preservando a invariante cúbica."""
    s = -q - r
    rq = round(q)
    rr = round(r)
    rs = round(s)

    q_diff = abs(rq - q)
    r_diff = abs(rr - r)
    s_diff = abs(rs - s)

    if q_diff > r_diff and q_diff > s_diff:
        rq = -rr - rs
    elif r_diff > s_diff:
        rr = -rq - rs

    return (int(rq), int(rr))


def pixel_to_hex(
    x: float,
    y: float,
    hex_size: float,
    iso_y_scale: float = DEFAULT_ISO_Y_SCALE,
    orientation: Orientation = "pointy_top",
) -> AxialCoord:
    """Converte coordenada de pixel ``(x, y)`` para o hexágono axial ``(q, r)`` mais próximo."""
    _validate_hex_size(hex_size)
    _validate_iso_y_scale(iso_y_scale)
    _validate_orientation(orientation)

    unscaled_y = y / iso_y_scale
    if orientation == "pointy_top":
        qf = ((_SQRT3 / 3.0) * x - (1.0 / 3.0) * unscaled_y) / hex_size
        rf = ((2.0 / 3.0) * unscaled_y) / hex_size
    else:
        qf = ((2.0 / 3.0) * x) / hex_size
        rf = ((-1.0 / 3.0) * x + (_SQRT3 / 3.0) * unscaled_y) / hex_size

    return cube_round(qf, rf)


def hex_neighbors(q: int, r: int) -> tuple[AxialCoord, ...]:
    """Retorna os 6 vizinhos diretos de ``(q, r)`` na ordem fixa de ``HEX_DIRECTIONS``."""
    return tuple((q + dq, r + dr) for dq, dr in HEX_DIRECTIONS)


def hex_distance(a: AxialCoord, b: AxialCoord) -> int:
    """Retorna a distância em passos hexagonais entre duas coordenadas axiais."""
    dq = a[0] - b[0]
    dr = a[1] - b[1]
    return (abs(dq) + abs(dr) + abs(dq + dr)) // 2


def hex_corners(
    q: int,
    r: int,
    hex_size: float,
    iso_y_scale: float = DEFAULT_ISO_Y_SCALE,
    orientation: Orientation = "pointy_top",
) -> tuple[PixelPoint, ...]:
    """Retorna os 6 vértices em pixel do hexágono ``(q, r)`` já achatados por ``iso_y_scale``."""
    cx, cy = hex_to_pixel(q, r, hex_size, iso_y_scale, orientation)
    angle_offset = -30.0 if orientation == "pointy_top" else 0.0

    corners: list[PixelPoint] = []
    for i in range(6):
        angle_rad = math.radians(60.0 * i + angle_offset)
        vx = cx + hex_size * math.cos(angle_rad)
        vy = cy + hex_size * math.sin(angle_rad) * iso_y_scale
        corners.append((float(vx), float(vy)))

    return tuple(corners)


__all__ = [
    "AxialCoord",
    "DEFAULT_ISO_Y_SCALE",
    "HEX_DIRECTIONS",
    "MAX_SUGGESTED_ISO_Y_SCALE",
    "MIN_SUGGESTED_ISO_Y_SCALE",
    "Orientation",
    "PixelPoint",
    "cube_round",
    "hex_corners",
    "hex_distance",
    "hex_neighbors",
    "hex_to_pixel",
    "pixel_to_hex",
]
