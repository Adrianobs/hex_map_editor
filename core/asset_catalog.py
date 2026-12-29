"""Catálogo global de assets PNG RGBA e fatiamento de spritesheets verticais.

Módulo de domínio puro (sem dependências de PySide6, PyQt ou editor/).
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from PIL import Image, UnidentifiedImageError

from core.map_model import AssetKind

ASSETS_DIRNAME = "assets"
AUTOTILES_SUBDIR = "autotiles"
TILES_SUBDIR = "tiles"
DEFAULT_TILE_WIDTH = 32
DEFAULT_TILE_HEIGHT = 32


@dataclass(frozen=True, slots=True)
class TileSlice:
    """Recorte individual de um tile dentro de um spritesheet PNG RGBA."""

    asset_kind: AssetKind
    asset_file: str
    tile_index: int
    column: int
    row: int
    x: int
    y: int
    width: int
    height: int
    is_transparent: bool
    rgba_bytes: bytes | None = None


@dataclass(frozen=True, slots=True)
class AssetEntry:
    """Metadados e recortes de um arquivo de asset PNG descoberto no catálogo."""

    asset_kind: AssetKind
    asset_file: str
    path: Path
    width: int
    height: int
    columns: int
    rows: int
    tile_width: int
    tile_height: int
    tiles: tuple[TileSlice, ...]

    @property
    def cols(self) -> int:
        """Alias para ``columns``."""
        return self.columns


@dataclass(frozen=True, slots=True)
class AssetCatalog:
    """Catálogo global de autotiles e tiles descobertos no projeto."""

    assets_root: Path
    autotiles: tuple[AssetEntry, ...]
    tiles: tuple[AssetEntry, ...]
    warnings: tuple[str, ...] = ()

    def all_entries(self) -> tuple[AssetEntry, ...]:
        """Retorna todas as entradas (autotiles seguidos de tiles)."""
        return self.autotiles + self.tiles

    def get_entry(self, asset_kind: AssetKind, asset_file: str) -> AssetEntry | None:
        """Busca uma entrada pelo tipo e nome do arquivo."""
        entries = self.autotiles if asset_kind == "autotile" else self.tiles
        for entry in entries:
            if entry.asset_file == asset_file:
                return entry
        return None

    def get_tile_slice(
        self,
        asset_kind: AssetKind,
        asset_file: str,
        tile_index: int,
    ) -> TileSlice | None:
        """Busca um recorte específico pelo tipo, arquivo e índice do tile."""
        entry = self.get_entry(asset_kind, asset_file)
        if entry is None:
            return None
        for tile_slice in entry.tiles:
            if tile_slice.tile_index == tile_index:
                return tile_slice
        return None


def load_rgba_image(path: Path) -> Image.Image:
    """Carrega um arquivo PNG garantindo modo RGBA com canal alfa preservado."""
    with Image.open(path) as img:
        return img.convert("RGBA")


def is_image_fully_transparent(image: Image.Image) -> bool:
    """Retorna True se todos os pixels da imagem possuírem alpha == 0."""
    rgba = image if image.mode == "RGBA" else image.convert("RGBA")
    _, max_alpha = rgba.getchannel("A").getextrema()
    return int(max_alpha) == 0


def extract_tile_rgba(entry: AssetEntry, tile_slice: TileSlice) -> bytes:
    """Extrai sob demanda os bytes RGBA de um ``TileSlice`` a partir do arquivo."""
    if tile_slice.rgba_bytes is not None:
        return tile_slice.rgba_bytes
    image = load_rgba_image(entry.path)
    box = (
        tile_slice.x,
        tile_slice.y,
        tile_slice.x + tile_slice.width,
        tile_slice.y + tile_slice.height,
    )
    return image.crop(box).tobytes()


def slice_spritesheet(
    path: Path,
    asset_kind: AssetKind,
    *,
    tile_width: int = DEFAULT_TILE_WIDTH,
    tile_height: int = DEFAULT_TILE_HEIGHT,
    skip_transparent: bool = True,
    skip_empty: bool | None = None,
    include_rgba: bool = False,
) -> AssetEntry:
    """Carrega e fatia um PNG RGBA com largura fixa e altura vertical ilimitada.

    A leitura segue a ordem esquerda -> direita, cima -> baixo.
    O ``tile_index`` corresponde ao índice da célula na grade (``row * columns + col``),
    mantendo estabilidade mesmo quando células 100% transparentes são ignoradas.
    """
    if tile_width <= 0 or tile_height <= 0:
        raise ValueError("tile_width e tile_height devem ser inteiros positivos.")

    should_skip_empty = skip_transparent if skip_empty is None else skip_empty
    image = load_rgba_image(path)
    width, height = image.size
    columns = width // tile_width
    rows = height // tile_height

    if columns < 1 or rows < 1:
        raise ValueError(
            f"Imagem '{path.name}' ({width}x{height}) é menor que o tamanho de tile "
            f"({tile_width}x{tile_height})."
        )

    slices: list[TileSlice] = []
    for row in range(rows):
        y = row * tile_height
        for col in range(columns):
            x = col * tile_width
            tile_index = row * columns + col
            crop = image.crop((x, y, x + tile_width, y + tile_height))
            transparent = is_image_fully_transparent(crop)
            if should_skip_empty and transparent:
                continue
            slices.append(
                TileSlice(
                    asset_kind=asset_kind,
                    asset_file=path.name,
                    tile_index=tile_index,
                    column=col,
                    row=row,
                    x=x,
                    y=y,
                    width=tile_width,
                    height=tile_height,
                    is_transparent=transparent,
                    rgba_bytes=crop.tobytes() if include_rgba else None,
                )
            )

    return AssetEntry(
        asset_kind=asset_kind,
        asset_file=path.name,
        path=path,
        width=width,
        height=height,
        columns=columns,
        rows=rows,
        tile_width=tile_width,
        tile_height=tile_height,
        tiles=tuple(slices),
    )


def _resolve_assets_root(root: Path) -> Path:
    """Resolve a pasta ``assets/`` a partir da raiz do projeto ou da própria pasta."""
    candidate = root / ASSETS_DIRNAME
    if candidate.is_dir():
        return candidate
    if (root / AUTOTILES_SUBDIR).is_dir() or (root / TILES_SUBDIR).is_dir():
        return root
    return candidate


def _scan_category_dir(
    directory: Path,
    asset_kind: AssetKind,
    *,
    tile_width: int,
    tile_height: int,
    skip_transparent: bool,
    include_rgba: bool,
    warnings: list[str],
) -> tuple[AssetEntry, ...]:
    if not directory.is_dir():
        return ()

    png_files = sorted(
        (
            item
            for item in directory.iterdir()
            if item.is_file() and item.suffix.lower() == ".png"
        ),
        key=lambda p: (p.name.casefold(), p.name),
    )

    entries: list[AssetEntry] = []
    for png_path in png_files:
        try:
            entry = slice_spritesheet(
                png_path,
                asset_kind,
                tile_width=tile_width,
                tile_height=tile_height,
                skip_transparent=skip_transparent,
                include_rgba=include_rgba,
            )
        except (OSError, UnidentifiedImageError, ValueError) as exc:
            warnings.append(f"{asset_kind}/{png_path.name}: {exc}")
            continue
        entries.append(entry)

    return tuple(entries)


def scan_asset_catalog(
    root: Path | str,
    *,
    tile_width: int = DEFAULT_TILE_WIDTH,
    tile_height: int = DEFAULT_TILE_HEIGHT,
    skip_transparent: bool = True,
    skip_empty: bool | None = None,
    include_rgba: bool = False,
) -> AssetCatalog:
    """Varre ``assets/autotiles/`` e ``assets/tiles/`` e retorna o catálogo global."""
    if tile_width <= 0 or tile_height <= 0:
        raise ValueError("tile_width e tile_height devem ser inteiros positivos.")

    should_skip_empty = skip_transparent if skip_empty is None else skip_empty
    assets_root = _resolve_assets_root(Path(root))
    warnings: list[str] = []

    autotiles = _scan_category_dir(
        assets_root / AUTOTILES_SUBDIR,
        "autotile",
        tile_width=tile_width,
        tile_height=tile_height,
        skip_transparent=should_skip_empty,
        include_rgba=include_rgba,
        warnings=warnings,
    )
    tiles = _scan_category_dir(
        assets_root / TILES_SUBDIR,
        "tile",
        tile_width=tile_width,
        tile_height=tile_height,
        skip_transparent=should_skip_empty,
        include_rgba=include_rgba,
        warnings=warnings,
    )

    return AssetCatalog(
        assets_root=assets_root,
        autotiles=autotiles,
        tiles=tiles,
        warnings=tuple(warnings),
    )
