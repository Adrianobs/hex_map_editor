"""Testes unitários para core.hex_math."""

from __future__ import annotations

import math

import pytest

from core.hex_math import (
    DEFAULT_ISO_Y_SCALE,
    HEX_DIRECTIONS,
    Orientation,
    cube_round,
    hex_corners,
    hex_distance,
    hex_neighbors,
    hex_to_pixel,
    pixel_to_hex,
)


@pytest.mark.parametrize("orientation", ["pointy_top", "flat_top"])
def test_origin_maps_to_zero(orientation: Orientation) -> None:
    x, y = hex_to_pixel(
        0, 0, hex_size=48.0, iso_y_scale=DEFAULT_ISO_Y_SCALE, orientation=orientation
    )
    assert (x, y) == (0.0, 0.0)


@pytest.mark.parametrize("orientation", ["pointy_top", "flat_top"])
def test_iso_y_scale_affects_only_y_axis(orientation: Orientation) -> None:
    x_iso, y_iso = hex_to_pixel(
        3, -2, hex_size=40.0, iso_y_scale=0.70, orientation=orientation
    )
    x_full, y_full = hex_to_pixel(
        3, -2, hex_size=40.0, iso_y_scale=1.0, orientation=orientation
    )

    assert x_iso == pytest.approx(x_full)
    assert y_iso == pytest.approx(y_full * 0.70)


@pytest.mark.parametrize("orientation", ["pointy_top", "flat_top"])
@pytest.mark.parametrize("iso_y_scale", [0.65, 0.70, 0.75, 1.0])
def test_round_trip_axial_to_pixel_and_back(
    orientation: Orientation, iso_y_scale: float
) -> None:
    hex_size = 36.0
    for q in range(-5, 6):
        for r in range(-5, 6):
            px, py = hex_to_pixel(
                q, r, hex_size=hex_size, iso_y_scale=iso_y_scale, orientation=orientation
            )
            assert (
                pixel_to_hex(
                    px, py, hex_size=hex_size, iso_y_scale=iso_y_scale, orientation=orientation
                )
                == (q, r)
            )


@pytest.mark.parametrize("orientation", ["pointy_top", "flat_top"])
@pytest.mark.parametrize("iso_y_scale", [0.65, 0.70, 0.75])
def test_pixel_to_hex_with_inner_offsets_stays_in_same_hex(
    orientation: Orientation, iso_y_scale: float
) -> None:
    hex_size = 50.0
    target = (-2, 3)
    cx, cy = hex_to_pixel(
        target[0], target[1], hex_size=hex_size, iso_y_scale=iso_y_scale, orientation=orientation
    )

    offset_radius = hex_size * 0.40
    for angle_deg in range(0, 360, 30):
        rad = math.radians(angle_deg)
        dx = offset_radius * math.cos(rad)
        dy = offset_radius * math.sin(rad) * iso_y_scale
        result = pixel_to_hex(
            cx + dx,
            cy + dy,
            hex_size=hex_size,
            iso_y_scale=iso_y_scale,
            orientation=orientation,
        )
        assert result == target


def test_cube_round_branches_and_invariant() -> None:
    # Próximo ao centro
    assert cube_round(0.1, -0.1) == (0, 0)

    # Caso disparando correção em q_diff (q_diff > r_diff e q_diff > s_diff)
    # q=0.45 -> rq=0 (diff 0.45), r=0.40 -> rr=0 (diff 0.40), s=-0.85 -> rs=-1 (diff 0.15)
    # rq corrigido = -0 - (-1) = 1
    q1, r1 = cube_round(0.45, 0.40)
    assert (q1, r1) == (1, 0)
    assert q1 + r1 + (-q1 - r1) == 0

    # Caso disparando correção em r_diff (r_diff >= q_diff e r_diff > s_diff)
    # q=0.40 -> rq=0 (diff 0.40), r=0.45 -> rr=0 (diff 0.45), s=-0.85 -> rs=-1 (diff 0.15)
    # rr corrigido = -0 - (-1) = 1
    q2, r2 = cube_round(0.40, 0.45)
    assert (q2, r2) == (0, 1)
    assert q2 + r2 + (-q2 - r2) == 0

    # Caso disparando correção em s_diff (branch else)
    # q=0.40 -> rq=0 (diff 0.40), r=-0.85 -> rr=-1 (diff 0.15), s=0.45 -> rs=0 (diff 0.45)
    # rs corrigido = -0 - (-1) = 1; q e r mantêm (0, -1)
    q3, r3 = cube_round(0.40, -0.85)
    assert (q3, r3) == (0, -1)
    assert q3 + r3 + (-q3 - r3) == 0


def test_hex_directions_and_neighbors_deterministic_and_reciprocal() -> None:
    assert len(HEX_DIRECTIONS) == 6
    assert len(set(HEX_DIRECTIONS)) == 6
    assert (0, 0) not in HEX_DIRECTIONS

    origin = (2, -1)
    neighbors = hex_neighbors(*origin)
    expected = tuple((origin[0] + dq, origin[1] + dr) for dq, dr in HEX_DIRECTIONS)
    assert neighbors == expected
    assert len(neighbors) == 6
    assert len(set(neighbors)) == 6

    for nb in neighbors:
        assert hex_distance(origin, nb) == 1
        assert origin in hex_neighbors(*nb)


def test_hex_distance_properties() -> None:
    assert hex_distance((0, 0), (0, 0)) == 0
    assert hex_distance((3, -2), (3, -2)) == 0
    assert hex_distance((0, 0), (3, 0)) == 3
    assert hex_distance((0, 0), (2, -2)) == 2
    assert hex_distance((-2, 3), (1, -1)) == hex_distance((1, -1), (-2, 3))
    assert hex_distance((-2, 3), (1, -1)) == 4


@pytest.mark.parametrize("orientation", ["pointy_top", "flat_top"])
@pytest.mark.parametrize("iso_y_scale", [0.65, 0.70, 0.75, 1.0])
def test_hex_corners_count_centroid_radius_and_flattening(
    orientation: Orientation, iso_y_scale: float
) -> None:
    hex_size = 32.0
    q, r = -1, 2
    cx, cy = hex_to_pixel(q, r, hex_size=hex_size, iso_y_scale=iso_y_scale, orientation=orientation)
    corners = hex_corners(q, r, hex_size=hex_size, iso_y_scale=iso_y_scale, orientation=orientation)

    assert len(corners) == 6
    assert len(set(corners)) == 6

    mean_x = sum(vx for vx, _ in corners) / 6.0
    mean_y = sum(vy for _, vy in corners) / 6.0
    assert mean_x == pytest.approx(cx)
    assert mean_y == pytest.approx(cy)

    for vx, vy in corners:
        unscaled_radius = math.hypot(vx - cx, (vy - cy) / iso_y_scale)
        assert unscaled_radius == pytest.approx(hex_size)

    # Verifica que o achatamento vertical em relação a iso_y_scale=1.0 é exato
    corners_full = hex_corners(q, r, hex_size=hex_size, iso_y_scale=1.0, orientation=orientation)
    for (vx_iso, vy_iso), (vx_full, vy_full) in zip(corners, corners_full, strict=True):
        assert vx_iso == pytest.approx(vx_full)
        assert vy_iso == pytest.approx(vy_full * iso_y_scale)


@pytest.mark.parametrize("invalid_hex_size", [0.0, -1.0, -32.5, math.nan, math.inf, -math.inf])
def test_invalid_hex_size_raises_value_error(invalid_hex_size: float) -> None:
    with pytest.raises(ValueError, match="hex_size"):
        hex_to_pixel(0, 0, hex_size=invalid_hex_size)
    with pytest.raises(ValueError, match="hex_size"):
        pixel_to_hex(0.0, 0.0, hex_size=invalid_hex_size)
    with pytest.raises(ValueError, match="hex_size"):
        hex_corners(0, 0, hex_size=invalid_hex_size)


@pytest.mark.parametrize(
    "invalid_iso_y_scale", [0.0, -0.5, 1.01, 2.0, math.nan, math.inf, -math.inf]
)
def test_invalid_iso_y_scale_raises_value_error(invalid_iso_y_scale: float) -> None:
    with pytest.raises(ValueError, match="iso_y_scale"):
        hex_to_pixel(0, 0, hex_size=32.0, iso_y_scale=invalid_iso_y_scale)
    with pytest.raises(ValueError, match="iso_y_scale"):
        pixel_to_hex(0.0, 0.0, hex_size=32.0, iso_y_scale=invalid_iso_y_scale)
    with pytest.raises(ValueError, match="iso_y_scale"):
        hex_corners(0, 0, hex_size=32.0, iso_y_scale=invalid_iso_y_scale)


def test_invalid_orientation_raises_value_error() -> None:
    with pytest.raises(ValueError, match="orientation"):
        hex_to_pixel(0, 0, hex_size=32.0, orientation="diagonal")  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="orientation"):
        pixel_to_hex(0.0, 0.0, hex_size=32.0, orientation="diagonal")  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="orientation"):
        hex_corners(0, 0, hex_size=32.0, orientation="diagonal")  # type: ignore[arg-type]
