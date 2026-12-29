"""Testes unitários de câmera, projeção isométrica, escala 3D, âncora e Y-sorting."""

from __future__ import annotations

import math

import pytest

from core.hex_math import hex_to_pixel, pixel_to_hex
from core.map_model import MapLayer, PlacedTile
from editor.canvas import (
    MAX_ZOOM,
    MIN_ZOOM,
    clamp_zoom,
    compute_tile_world_rect,
    get_layer_render_order,
    screen_to_world_point,
    world_to_screen_point,
    zoom_around_point,
)


@pytest.mark.parametrize(
    ("wx", "wy", "zoom", "pan_x", "pan_y"),
    [
        (0.0, 0.0, 1.0, 0.0, 0.0),
        (120.5, -45.25, 1.75, 300.0, 180.0),
        (-80.0, 210.0, 0.5, -50.0, 40.0),
    ],
)
def test_world_screen_round_trip(
    wx: float,
    wy: float,
    zoom: float,
    pan_x: float,
    pan_y: float,
) -> None:
    sx, sy = world_to_screen_point(wx, wy, zoom, pan_x, pan_y)
    rwx, rwy = screen_to_world_point(sx, sy, zoom, pan_x, pan_y)
    assert math.isclose(rwx, wx, abs_tol=1e-9)
    assert math.isclose(rwy, wy, abs_tol=1e-9)


@pytest.mark.parametrize("orientation", ["pointy_top", "flat_top"])
def test_isometric_projection_consistency(orientation: str) -> None:
    hex_size = 32.0
    iso_y_scale = 0.70
    zoom = 1.5
    pan_x = 120.0
    pan_y = 90.0

    for q in range(-2, 4):
        for r in range(-2, 4):
            wx, wy = hex_to_pixel(q, r, hex_size, iso_y_scale, orientation)  # type: ignore[arg-type]
            sx, sy = world_to_screen_point(wx, wy, zoom, pan_x, pan_y)
            rw_x, rw_y = screen_to_world_point(sx, sy, zoom, pan_x, pan_y)
            assert pixel_to_hex(rw_x, rw_y, hex_size, iso_y_scale, orientation) == (q, r)  # type: ignore[arg-type]


def test_zoom_around_point_keeps_anchor_world_coordinate_fixed() -> None:
    anchor_x = 420.0
    anchor_y = 260.0
    world_before = screen_to_world_point(anchor_x, anchor_y, 1.0, 80.0, 50.0)

    new_zoom, new_pan_x, new_pan_y = zoom_around_point(
        1.0, 80.0, 50.0, 2.25, anchor_x, anchor_y
    )
    world_after = screen_to_world_point(anchor_x, anchor_y, new_zoom, new_pan_x, new_pan_y)

    assert math.isclose(new_zoom, 2.25, abs_tol=1e-9)
    assert math.isclose(world_after[0], world_before[0], abs_tol=1e-6)
    assert math.isclose(world_after[1], world_before[1], abs_tol=1e-6)


def test_clamp_zoom_enforces_limits() -> None:
    assert clamp_zoom(0.01) == MIN_ZOOM
    assert clamp_zoom(99.0) == MAX_ZOOM
    assert clamp_zoom(1.5) == 1.5


def test_compute_tile_world_rect_scale_offset_and_anchors() -> None:
    tile_normal = PlacedTile(tileset_id="t", tile_id="0", scale=1.0, anchor="center")
    tile_large = PlacedTile(
        tileset_id="t",
        tile_id="1",
        scale=1.3,
        offset_x=6.0,
        offset_y=-4.0,
        anchor="bottom_center",
    )

    nx, ny, nw, nh = compute_tile_world_rect(100.0, 200.0, 32.0, tile_normal)
    lx, ly, lw, lh = compute_tile_world_rect(100.0, 200.0, 32.0, tile_large)

    assert math.isclose(lw, nw * 1.3, abs_tol=1e-9)
    assert math.isclose(lh, nh * 1.3, abs_tol=1e-9)
    assert math.isclose(nx + nw / 2.0, 100.0, abs_tol=1e-9)
    assert math.isclose(ny + nh / 2.0, 200.0, abs_tol=1e-9)
    assert math.isclose(lx + lw / 2.0, 106.0, abs_tol=1e-9)
    assert math.isclose(ly + lh, 196.0, abs_tol=1e-9)


def test_get_layer_render_order_ysorts_objects_by_base_y() -> None:
    layer = MapLayer(id="objects", name="Objetos", z_index=2)
    layer.tiles[(2, 2)] = PlacedTile(
        tileset_id="props", tile_id="tree_front", anchor="bottom_center", offset_y=0.0
    )
    layer.tiles[(0, 0)] = PlacedTile(
        tileset_id="props", tile_id="tree_back", anchor="bottom_center", offset_y=0.0
    )
    layer.tiles[(1, 1)] = PlacedTile(
        tileset_id="props", tile_id="tree_mid_high", anchor="bottom_center", offset_y=-10.0
    )
    layer.tiles[(0, 1)] = PlacedTile(
        tileset_id="props", tile_id="tree_mid_low", anchor="bottom_center", offset_y=12.0
    )

    ordered = get_layer_render_order(
        layer, hex_size=32.0, iso_y_scale=0.70, orientation="pointy_top"
    )
    coords = [coord for coord, _ in ordered]
    assert coords == [(0, 0), (1, 1), (0, 1), (2, 2)]
