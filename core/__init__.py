"""Camada de domínio puro do hex_map_editor (sem dependências de GUI)."""

from core.hex_math import (
    DEFAULT_ISO_Y_SCALE,
    HEX_DIRECTIONS,
    MAX_SUGGESTED_ISO_Y_SCALE,
    MIN_SUGGESTED_ISO_Y_SCALE,
    AxialCoord,
    Orientation,
    PixelPoint,
    cube_round,
    hex_corners,
    hex_distance,
    hex_neighbors,
    hex_to_pixel,
    pixel_to_hex,
)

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
