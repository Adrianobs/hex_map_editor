"""Testes unitários do gerador procedural de tiles e autotiles multi-tema."""

from __future__ import annotations

from pathlib import Path

import pytest

from core.asset_catalog import scan_asset_catalog, slice_spritesheet
from core.asset_generator import (
    AUTOTILE_GRID_COLS,
    AUTOTILE_GRID_ROWS,
    ENVIRONMENT_KINDS,
    THEME_IDS,
    THEME_PRESETS,
    GenerationConfig,
    generate_and_save_asset,
    generate_asset_image,
    generate_autotile,
    generate_tileset,
    get_theme_preset,
    list_theme_presets,
    resolve_output_path,
    sanitize_asset_filename,
)


def test_all_six_required_themes_are_registered() -> None:
    expected = {
        "medieval",
        "contemporaneo",
        "baixa_fantasia",
        "alta_fantasia",
        "futurista",
        "steampunk",
    }
    assert expected.issubset(set(THEME_PRESETS))
    assert set(THEME_IDS) == expected
    presets = list_theme_presets()
    assert len(presets) >= 6
    for theme_id in expected:
        preset = get_theme_preset(theme_id)
        assert preset.id == theme_id
        assert preset.palette_for("externo") != preset.palette_for("interno")


@pytest.mark.parametrize("theme", THEME_IDS)
@pytest.mark.parametrize("environment", ENVIRONMENT_KINDS)
def test_generate_tileset_all_themes_and_environments_rgba_transparency(
    theme: str,
    environment: str,
) -> None:
    image = generate_tileset(
        theme,
        environment,  # type: ignore[arg-type]
        tile_width=32,
        tile_height=32,
        cols=4,
        rows=3,
        seed=123,
    )
    assert image.mode == "RGBA"
    assert image.size == (4 * 32, 3 * 32)
    min_alpha, max_alpha = image.getchannel("A").getextrema()
    assert min_alpha == 0
    assert max_alpha > 0


@pytest.mark.parametrize("theme", THEME_IDS)
@pytest.mark.parametrize("environment", ENVIRONMENT_KINDS)
def test_generate_autotile_all_themes_and_environments_rgba_transparency(
    theme: str,
    environment: str,
) -> None:
    image = generate_autotile(
        theme,
        environment,  # type: ignore[arg-type]
        tile_width=32,
        tile_height=32,
        seed=456,
    )
    assert image.mode == "RGBA"
    assert image.size == (AUTOTILE_GRID_COLS * 32, AUTOTILE_GRID_ROWS * 32)
    min_alpha, max_alpha = image.getchannel("A").getextrema()
    assert min_alpha == 0
    assert max_alpha > 0


def test_seed_determinism_and_variation() -> None:
    cfg_a = GenerationConfig(
        kind="tile",
        environment="externo",
        theme="steampunk",
        filename="steam.png",
        tile_width=32,
        tile_height=32,
        cols=4,
        rows=2,
        seed=777,
    )
    cfg_b = GenerationConfig(
        kind="tile",
        environment="externo",
        theme="steampunk",
        filename="steam.png",
        tile_width=32,
        tile_height=32,
        cols=4,
        rows=2,
        seed=777,
    )
    cfg_c = GenerationConfig(
        kind="tile",
        environment="externo",
        theme="steampunk",
        filename="steam.png",
        tile_width=32,
        tile_height=32,
        cols=4,
        rows=2,
        seed=999,
    )

    img_a = generate_asset_image(cfg_a)
    img_b = generate_asset_image(cfg_b)
    img_c = generate_asset_image(cfg_c)

    assert img_a.tobytes() == img_b.tobytes()
    assert img_a.tobytes() != img_c.tobytes()


def test_tileset_vertical_spritesheet_catalog_compatibility(tmp_path: Path) -> None:
    config = GenerationConfig(
        kind="tile",
        environment="interno",
        theme="alta_fantasia",
        filename="salao_cristal",
        tile_width=32,
        tile_height=32,
        cols=4,
        rows=5,
        seed=10,
    )
    generated = generate_and_save_asset(config, tmp_path)

    assert generated.path == tmp_path / "assets" / "tiles" / "salao_cristal.png"
    assert generated.path.is_file()
    assert generated.width == 4 * 32
    assert generated.height == 5 * 32

    entry = slice_spritesheet(generated.path, "tile", tile_width=32, tile_height=32)
    assert entry.columns == 4
    assert entry.rows == 5
    assert len(entry.tiles) == 20

    catalog = scan_asset_catalog(tmp_path)
    assert catalog.get_entry("tile", "salao_cristal.png") is not None


def test_autotile_saved_and_discovered_by_catalog(tmp_path: Path) -> None:
    config = GenerationConfig(
        kind="autotile",
        environment="externo",
        theme="medieval",
        filename="grama_hex",
        tile_width=32,
        tile_height=32,
        cols=AUTOTILE_GRID_COLS,
        rows=AUTOTILE_GRID_ROWS,
        seed=21,
    )
    generated = generate_and_save_asset(config, tmp_path)

    assert generated.path == tmp_path / "assets" / "autotiles" / "grama_hex.png"
    assert generated.path.is_file()

    entry = slice_spritesheet(generated.path, "autotile", tile_width=32, tile_height=32)
    assert entry.columns == 8
    assert entry.rows == 8
    assert len(entry.tiles) == 64

    catalog = scan_asset_catalog(tmp_path)
    assert catalog.get_entry("autotile", "grama_hex.png") is not None


def test_sanitize_filename_and_path_traversal_protection(tmp_path: Path) -> None:
    assert sanitize_asset_filename("../evil/test") == "test.png"
    assert sanitize_asset_filename(r"..\..\a\b\c") == "c.png"
    assert sanitize_asset_filename("  meu mapa  ") == "meu_mapa.png"
    assert sanitize_asset_filename("tile_01.PNG") == "tile_01.png"

    with pytest.raises(ValueError):
        sanitize_asset_filename("")
    with pytest.raises(ValueError):
        sanitize_asset_filename("../../..")

    resolved_tile = resolve_output_path(tmp_path, "tile", "../fora/perigo")
    assert resolved_tile.parent == (tmp_path / "assets" / "tiles").resolve()
    assert resolved_tile.name == "perigo.png"

    resolved_auto = resolve_output_path(tmp_path, "autotile", r"..\fora\auto")
    assert resolved_auto.parent == (tmp_path / "assets" / "autotiles").resolve()
    assert resolved_auto.name == "auto.png"


def test_allow_overwrite_false_prevents_accidental_overwrite(tmp_path: Path) -> None:
    config = GenerationConfig(
        kind="tile",
        environment="externo",
        theme="futurista",
        filename="metal_deck.png",
        cols=2,
        rows=2,
        seed=5,
    )
    first = generate_and_save_asset(config, tmp_path, allow_overwrite=False)
    assert first.path.is_file()

    with pytest.raises(FileExistsError):
        generate_and_save_asset(config, tmp_path, allow_overwrite=False)
