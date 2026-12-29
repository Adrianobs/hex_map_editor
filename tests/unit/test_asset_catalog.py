"""Testes unitários para o catálogo global de assets (core/asset_catalog.py)."""

from __future__ import annotations

from pathlib import Path

import pytest
from PIL import Image

from core.asset_catalog import (
    extract_tile_rgba,
    is_image_fully_transparent,
    load_rgba_image,
    scan_asset_catalog,
    slice_spritesheet,
)
from core.map_model import HexMap, PlacedTile, validate_map_dict


def _save_solid_png(
    path: Path,
    size: tuple[int, int] = (32, 32),
    color: tuple[int, int, int, int] = (200, 100, 50, 255),
) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    img = Image.new("RGBA", size, color)
    img.save(path, format="PNG")
    return path


def test_scan_separates_categories_and_sorts_alphabetically(tmp_path: Path) -> None:
    autotiles_dir = tmp_path / "assets" / "autotiles"
    tiles_dir = tmp_path / "assets" / "tiles"

    for name in ("zeta.png", "Alpha.png", "beta.png"):
        _save_solid_png(autotiles_dir / name)
    for name in ("z_obj.png", "a_obj.png"):
        _save_solid_png(tiles_dir / name)

    catalog = scan_asset_catalog(tmp_path)

    assert catalog.warnings == ()
    assert [e.asset_file for e in catalog.autotiles] == [
        "Alpha.png",
        "beta.png",
        "zeta.png",
    ]
    assert all(e.asset_kind == "autotile" for e in catalog.autotiles)

    assert [e.asset_file for e in catalog.tiles] == ["a_obj.png", "z_obj.png"]
    assert all(e.asset_kind == "tile" for e in catalog.tiles)

    assert len(catalog.all_entries()) == 5
    assert catalog.get_entry("autotile", "Alpha.png") is catalog.autotiles[0]
    assert catalog.get_entry("tile", "z_obj.png") is catalog.tiles[1]
    assert catalog.get_entry("tile", "missing.png") is None


def test_rgba_alpha_channel_is_preserved(tmp_path: Path) -> None:
    png_path = tmp_path / "assets" / "tiles" / "alpha_test.png"
    png_path.parent.mkdir(parents=True, exist_ok=True)

    img = Image.new("RGBA", (32, 32), (0, 0, 0, 0))
    img.putpixel((0, 0), (255, 0, 0, 255))
    img.putpixel((1, 0), (0, 255, 0, 128))
    img.putpixel((2, 0), (0, 0, 255, 0))
    img.save(png_path, format="PNG")

    loaded = load_rgba_image(png_path)
    assert loaded.mode == "RGBA"
    assert loaded.getpixel((0, 0)) == (255, 0, 0, 255)
    assert loaded.getpixel((1, 0)) == (0, 255, 0, 128)
    assert loaded.getpixel((2, 0)) == (0, 0, 255, 0)
    assert not is_image_fully_transparent(loaded)

    entry = slice_spritesheet(png_path, "tile", tile_width=32, tile_height=32)
    assert len(entry.tiles) == 1
    tile = entry.tiles[0]
    assert tile.is_transparent is False

    raw = extract_tile_rgba(entry, tile)
    reconstructed = Image.frombytes("RGBA", (tile.width, tile.height), raw)
    assert reconstructed.getpixel((0, 0)) == (255, 0, 0, 255)
    assert reconstructed.getpixel((1, 0)) == (0, 255, 0, 128)
    assert reconstructed.getpixel((2, 0)) == (0, 0, 255, 0)


def test_vertical_spritesheet_unlimited_height_and_reading_order(
    tmp_path: Path,
) -> None:
    cols = 2
    rows = 50
    tile_w = 32
    tile_h = 32
    png_path = tmp_path / "assets" / "tiles" / "tall_sheet.png"
    png_path.parent.mkdir(parents=True, exist_ok=True)

    img = Image.new("RGBA", (cols * tile_w, rows * tile_h), (0, 0, 0, 0))
    for r in range(rows):
        for c in range(cols):
            idx = r * cols + c
            cell = Image.new("RGBA", (tile_w, tile_h), (idx % 256, r, c, 255))
            img.paste(cell, (c * tile_w, r * tile_h))
    img.save(png_path, format="PNG")

    entry = slice_spritesheet(
        png_path,
        "tile",
        tile_width=tile_w,
        tile_height=tile_h,
        include_rgba=True,
    )

    assert entry.width == cols * tile_w
    assert entry.height == rows * tile_h
    assert entry.columns == cols
    assert entry.cols == cols
    assert entry.rows == rows
    assert len(entry.tiles) == cols * rows

    for expected_idx, tile in enumerate(entry.tiles):
        expected_row, expected_col = divmod(expected_idx, cols)
        assert tile.tile_index == expected_idx
        assert tile.row == expected_row
        assert tile.column == expected_col
        assert tile.x == expected_col * tile_w
        assert tile.y == expected_row * tile_h
        assert tile.rgba_bytes is not None
        cell_img = Image.frombytes("RGBA", (tile_w, tile_h), tile.rgba_bytes)
        assert cell_img.getpixel((0, 0)) == (
            expected_idx % 256,
            expected_row,
            expected_col,
            255,
        )


def test_skip_transparent_vs_include_transparent(tmp_path: Path) -> None:
    png_path = tmp_path / "assets" / "tiles" / "sparse.png"
    png_path.parent.mkdir(parents=True, exist_ok=True)

    # Grade 2x2 de 32x32; célula (col=1, row=0) -> tile_index=1 fica 100% transparente.
    img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    img.paste(Image.new("RGBA", (32, 32), (255, 0, 0, 255)), (0, 0))
    img.paste(Image.new("RGBA", (32, 32), (0, 255, 0, 255)), (0, 32))
    img.paste(Image.new("RGBA", (32, 32), (0, 0, 255, 255)), (32, 32))
    img.save(png_path, format="PNG")

    entry_skipped = slice_spritesheet(
        png_path, "tile", tile_width=32, tile_height=32, skip_transparent=True
    )
    assert len(entry_skipped.tiles) == 3
    assert [t.tile_index for t in entry_skipped.tiles] == [0, 2, 3]
    assert all(not t.is_transparent for t in entry_skipped.tiles)

    entry_all = slice_spritesheet(
        png_path, "tile", tile_width=32, tile_height=32, skip_transparent=False
    )
    assert len(entry_all.tiles) == 4
    assert [t.tile_index for t in entry_all.tiles] == [0, 1, 2, 3]
    assert entry_all.tiles[1].is_transparent is True

    # Alias skip_empty também suportado.
    entry_alias = slice_spritesheet(
        png_path, "tile", tile_width=32, tile_height=32, skip_empty=False
    )
    assert [t.tile_index for t in entry_alias.tiles] == [0, 1, 2, 3]


def test_catalog_slices_are_compatible_with_map_model(tmp_path: Path) -> None:
    _save_solid_png(tmp_path / "assets" / "autotiles" / "grass.png", size=(64, 64))
    catalog = scan_asset_catalog(tmp_path, tile_width=32, tile_height=32)

    tile_slice = catalog.get_tile_slice("autotile", "grass.png", 2)
    assert tile_slice is not None

    hex_map = HexMap(name="Mapa Teste", width=4, height=4)
    hex_map.layers[0].tiles[(0, 0)] = PlacedTile(
        tileset_id=tile_slice.asset_file,
        tile_id=str(tile_slice.tile_index),
        asset_kind=tile_slice.asset_kind,
        asset_file=tile_slice.asset_file,
        tile_index=tile_slice.tile_index,
    )
    validate_map_dict(hex_map.to_dict())


def test_missing_and_empty_directories_and_non_png_files(tmp_path: Path) -> None:
    # Pastas inexistentes -> catálogo vazio sem exceção.
    empty_catalog = scan_asset_catalog(tmp_path)
    assert empty_catalog.autotiles == ()
    assert empty_catalog.tiles == ()
    assert empty_catalog.warnings == ()

    # Pastas vazias + arquivos não-PNG -> ignorados silenciosamente.
    autotiles_dir = tmp_path / "assets" / "autotiles"
    tiles_dir = tmp_path / "assets" / "tiles"
    autotiles_dir.mkdir(parents=True)
    tiles_dir.mkdir(parents=True)
    (autotiles_dir / "readme.txt").write_text("ignorar", encoding="utf-8")
    (tiles_dir / "notes.md").write_text("ignorar", encoding="utf-8")
    (tiles_dir / "subdir").mkdir()

    catalog = scan_asset_catalog(tmp_path)
    assert catalog.autotiles == ()
    assert catalog.tiles == ()
    assert catalog.warnings == ()


def test_corrupted_and_undersized_pngs_produce_warnings_without_crashing(
    tmp_path: Path,
) -> None:
    tiles_dir = tmp_path / "assets" / "tiles"
    tiles_dir.mkdir(parents=True)

    (tiles_dir / "broken.png").write_bytes(b"not a valid png")
    _save_solid_png(tiles_dir / "too_small.png", size=(16, 16))
    _save_solid_png(tiles_dir / "valid.png", size=(32, 32))

    catalog = scan_asset_catalog(tmp_path, tile_width=32, tile_height=32)

    assert [e.asset_file for e in catalog.tiles] == ["valid.png"]
    assert len(catalog.warnings) == 2
    assert any("broken.png" in w for w in catalog.warnings)
    assert any("too_small.png" in w for w in catalog.warnings)


def test_invalid_tile_dimensions_raise_value_error(tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        scan_asset_catalog(tmp_path, tile_width=0, tile_height=32)

    png_path = _save_solid_png(tmp_path / "valid.png", size=(32, 32))
    with pytest.raises(ValueError):
        slice_spritesheet(png_path, "tile", tile_width=32, tile_height=-1)
