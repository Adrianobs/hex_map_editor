"""Gerador procedural determinístico de tiles e autotiles multi-tema (PNG RGBA).

Módulo de domínio puro (sem dependências de PySide6, PyQt ou editor/).
"""

from __future__ import annotations

import math
import random
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from PIL import Image, ImageDraw

from core.asset_catalog import (
    ASSETS_DIRNAME,
    AUTOTILES_SUBDIR,
    DEFAULT_TILE_HEIGHT,
    DEFAULT_TILE_WIDTH,
    TILES_SUBDIR,
)
from core.autotile import (
    BIT_EAST,
    BIT_NORTHEAST,
    BIT_NORTHWEST,
    BIT_SOUTHEAST,
    BIT_SOUTHWEST,
    BIT_WEST,
)

ThemeId = Literal[
    "medieval",
    "contemporaneo",
    "baixa_fantasia",
    "alta_fantasia",
    "futurista",
    "steampunk",
]
EnvironmentKind = Literal["externo", "interno"]
AssetGenKind = Literal["tile", "autotile"]

RGBA = tuple[int, int, int, int]

AUTOTILE_GRID_COLS = 8
AUTOTILE_GRID_ROWS = 8
DEFAULT_SEED = 42

_INVALID_FILENAME_CHARS_RE = re.compile(r"[^A-Za-z0-9._-]+")
_MULTI_UNDERSCORE_RE = re.compile(r"_+")


@dataclass(frozen=True, slots=True)
class EnvironmentPalette:
    """Paleta RGBA para um ambiente (externo ou interno) dentro de um tema."""

    primary: RGBA
    secondary: RGBA
    accent: RGBA
    border: RGBA
    shadow: RGBA
    prop_primary: RGBA
    prop_secondary: RGBA


@dataclass(frozen=True, slots=True)
class ThemePreset:
    """Preset extensível de cores e estilo para um tema."""

    id: str
    label: str
    externo: EnvironmentPalette
    interno: EnvironmentPalette

    def palette_for(self, environment: EnvironmentKind) -> EnvironmentPalette:
        """Retorna a paleta correspondente ao ambiente informado."""
        if environment == "externo":
            return self.externo
        if environment == "interno":
            return self.interno
        raise ValueError(f"Ambiente inválido: {environment!r}.")


THEME_PRESETS: dict[str, ThemePreset] = {
    "medieval": ThemePreset(
        id="medieval",
        label="Medieval",
        externo=EnvironmentPalette(
            primary=(92, 134, 68, 255),
            secondary=(128, 114, 96, 255),
            accent=(166, 146, 108, 255),
            border=(62, 54, 46, 255),
            shadow=(42, 48, 36, 200),
            prop_primary=(56, 98, 48, 255),
            prop_secondary=(110, 76, 48, 255),
        ),
        interno=EnvironmentPalette(
            primary=(136, 104, 72, 255),
            secondary=(114, 112, 108, 255),
            accent=(168, 56, 52, 255),
            border=(66, 48, 34, 255),
            shadow=(38, 28, 22, 200),
            prop_primary=(158, 122, 82, 255),
            prop_secondary=(212, 178, 96, 255),
        ),
    ),
    "contemporaneo": ThemePreset(
        id="contemporaneo",
        label="Contemporâneo",
        externo=EnvironmentPalette(
            primary=(112, 118, 124, 255),
            secondary=(96, 142, 84, 255),
            accent=(220, 198, 86, 255),
            border=(58, 62, 68, 255),
            shadow=(34, 38, 44, 200),
            prop_primary=(76, 116, 72, 255),
            prop_secondary=(164, 170, 178, 255),
        ),
        interno=EnvironmentPalette(
            primary=(208, 204, 196, 255),
            secondary=(156, 162, 170, 255),
            accent=(74, 126, 178, 255),
            border=(88, 92, 98, 255),
            shadow=(50, 54, 60, 190),
            prop_primary=(118, 92, 70, 255),
            prop_secondary=(186, 194, 202, 255),
        ),
    ),
    "baixa_fantasia": ThemePreset(
        id="baixa_fantasia",
        label="Baixa Fantasia",
        externo=EnvironmentPalette(
            primary=(84, 108, 72, 255),
            secondary=(104, 96, 86, 255),
            accent=(142, 122, 92, 255),
            border=(48, 44, 40, 255),
            shadow=(30, 32, 28, 210),
            prop_primary=(58, 76, 52, 255),
            prop_secondary=(94, 72, 54, 255),
        ),
        interno=EnvironmentPalette(
            primary=(108, 88, 68, 255),
            secondary=(92, 90, 88, 255),
            accent=(138, 78, 54, 255),
            border=(52, 42, 34, 255),
            shadow=(28, 24, 20, 210),
            prop_primary=(126, 98, 68, 255),
            prop_secondary=(176, 146, 92, 255),
        ),
    ),
    "alta_fantasia": ThemePreset(
        id="alta_fantasia",
        label="Alta Fantasia",
        externo=EnvironmentPalette(
            primary=(74, 166, 118, 255),
            secondary=(144, 178, 204, 255),
            accent=(234, 198, 92, 255),
            border=(56, 84, 112, 255),
            shadow=(36, 52, 74, 200),
            prop_primary=(96, 198, 164, 255),
            prop_secondary=(186, 118, 224, 255),
        ),
        interno=EnvironmentPalette(
            primary=(218, 210, 232, 255),
            secondary=(164, 148, 196, 255),
            accent=(238, 196, 84, 255),
            border=(88, 72, 126, 255),
            shadow=(54, 42, 82, 195),
            prop_primary=(118, 186, 234, 255),
            prop_secondary=(216, 128, 196, 255),
        ),
    ),
    "futurista": ThemePreset(
        id="futurista",
        label="Futurista / Sci-Fi",
        externo=EnvironmentPalette(
            primary=(72, 84, 102, 255),
            secondary=(54, 64, 80, 255),
            accent=(64, 224, 242, 255),
            border=(32, 42, 56, 255),
            shadow=(18, 24, 34, 215),
            prop_primary=(96, 112, 134, 255),
            prop_secondary=(242, 106, 184, 255),
        ),
        interno=EnvironmentPalette(
            primary=(86, 98, 116, 255),
            secondary=(60, 70, 86, 255),
            accent=(72, 242, 212, 255),
            border=(38, 48, 62, 255),
            shadow=(20, 26, 36, 215),
            prop_primary=(126, 142, 162, 255),
            prop_secondary=(255, 168, 68, 255),
        ),
    ),
    "steampunk": ThemePreset(
        id="steampunk",
        label="Steampunk",
        externo=EnvironmentPalette(
            primary=(126, 102, 76, 255),
            secondary=(158, 118, 66, 255),
            accent=(212, 164, 78, 255),
            border=(68, 48, 34, 255),
            shadow=(42, 30, 22, 210),
            prop_primary=(184, 118, 62, 255),
            prop_secondary=(118, 146, 132, 255),
        ),
        interno=EnvironmentPalette(
            primary=(118, 82, 56, 255),
            secondary=(146, 108, 68, 255),
            accent=(218, 172, 82, 255),
            border=(64, 42, 28, 255),
            shadow=(38, 24, 18, 210),
            prop_primary=(186, 128, 66, 255),
            prop_secondary=(104, 138, 122, 255),
        ),
    ),
}

THEME_IDS: tuple[ThemeId, ...] = (
    "medieval",
    "contemporaneo",
    "baixa_fantasia",
    "alta_fantasia",
    "futurista",
    "steampunk",
)
ENVIRONMENT_KINDS: tuple[EnvironmentKind, ...] = ("externo", "interno")
ASSET_GEN_KINDS: tuple[AssetGenKind, ...] = ("autotile", "tile")


@dataclass(frozen=True, slots=True)
class GenerationConfig:
    """Configuração de geração procedural de um asset PNG RGBA."""

    kind: AssetGenKind
    environment: EnvironmentKind
    theme: str
    filename: str
    tile_width: int = DEFAULT_TILE_WIDTH
    tile_height: int = DEFAULT_TILE_HEIGHT
    cols: int = 4
    rows: int = 4
    seed: int = DEFAULT_SEED


@dataclass(frozen=True, slots=True)
class GeneratedAsset:
    """Resultado de um asset gerado e salvo em disco."""

    kind: AssetGenKind
    theme: str
    environment: EnvironmentKind
    path: Path
    width: int
    height: int
    cols: int
    rows: int
    tile_width: int
    tile_height: int
    seed: int


def get_theme_preset(theme: str) -> ThemePreset:
    """Retorna o preset registrado para ``theme`` ou levanta ``ValueError``."""
    preset = THEME_PRESETS.get(theme)
    if preset is None:
        valid = ", ".join(sorted(THEME_PRESETS))
        raise ValueError(f"Tema desconhecido: {theme!r}. Temas disponíveis: {valid}.")
    return preset


def list_theme_presets() -> tuple[ThemePreset, ...]:
    """Retorna todos os presets de tema registrados."""
    return tuple(THEME_PRESETS.values())


def sanitize_asset_filename(raw_name: str) -> str:
    """Sanitiza um nome de arquivo de asset garantindo extensão ``.png`` segura.

    Remove tentativas de *path traversal* (``..``, ``/``, ``\\``) e caracteres
    inválidos para o sistema de arquivos. Levanta ``ValueError`` se o nome
    resultante for vazio.
    """
    if not isinstance(raw_name, str):
        raise ValueError("O nome do arquivo deve ser uma string.")

    cleaned = raw_name.strip()
    if not cleaned:
        raise ValueError("O nome do arquivo não pode ser vazio.")

    # Bloqueia componentes de caminho e sequências de traversal.
    cleaned = cleaned.replace("\\", "/")
    parts = [part for part in cleaned.split("/") if part and part not in {".", ".."}]
    if not parts:
        raise ValueError("Nome de arquivo inválido.")
    candidate = parts[-1]
    candidate = candidate.replace("..", "")
    candidate = _INVALID_FILENAME_CHARS_RE.sub("_", candidate)
    candidate = _MULTI_UNDERSCORE_RE.sub("_", candidate).strip("._-")

    if candidate.lower().endswith(".png"):
        stem = candidate[:-4].strip("._-")
    else:
        stem = candidate

    if not stem:
        raise ValueError("Nome de arquivo inválido após sanitização.")

    return f"{stem}.png"


def _resolve_assets_base_dir(assets_root: Path | str) -> Path:
    root = Path(assets_root)
    if root.name == ASSETS_DIRNAME:
        return root
    if (root / AUTOTILES_SUBDIR).is_dir() or (root / TILES_SUBDIR).is_dir():
        return root
    return root / ASSETS_DIRNAME


def resolve_output_path(
    assets_root: Path | str,
    kind: AssetGenKind,
    raw_name: str,
    *,
    allow_overwrite: bool = False,
) -> Path:
    """Resolve o caminho de saída seguro em ``assets/tiles/`` ou ``assets/autotiles/``."""
    if kind not in ("tile", "autotile"):
        raise ValueError(f"Tipo de asset inválido: {kind!r}.")

    filename = sanitize_asset_filename(raw_name)
    base_dir = _resolve_assets_base_dir(assets_root)
    subdir = AUTOTILES_SUBDIR if kind == "autotile" else TILES_SUBDIR
    target_dir = (base_dir / subdir).resolve()
    target_path = (target_dir / filename).resolve()

    try:
        target_path.relative_to(target_dir)
    except ValueError as exc:
        raise ValueError("Caminho de saída fora do diretório permitido.") from exc

    if not allow_overwrite and target_path.exists():
        raise FileExistsError(
            f"O arquivo '{target_path.name}' já existe em '{target_dir}'."
        )

    return target_path


def _jitter_color(color: RGBA, rng: random.Random, delta: int = 16) -> RGBA:
    r, g, b, a = color
    return (
        max(0, min(255, r + rng.randint(-delta, delta))),
        max(0, min(255, g + rng.randint(-delta, delta))),
        max(0, min(255, b + rng.randint(-delta, delta))),
        a,
    )


def _validate_dimensions(
    tile_width: int,
    tile_height: int,
    cols: int,
    rows: int,
) -> None:
    if tile_width <= 0 or tile_height <= 0:
        raise ValueError("tile_width e tile_height devem ser inteiros positivos.")
    if cols <= 0 or rows <= 0:
        raise ValueError("cols e rows devem ser inteiros positivos.")


def _hex_polygon(
    cx: float,
    cy: float,
    rx: float,
    ry: float,
) -> list[tuple[float, float]]:
    points: list[tuple[float, float]] = []
    for i in range(6):
        angle = math.radians(60 * i - 30)
        points.append((cx + rx * math.cos(angle), cy + ry * math.sin(angle)))
    return points


def _draw_tile_cell(
    draw: ImageDraw.ImageDraw,
    x0: int,
    y0: int,
    tile_width: int,
    tile_height: int,
    palette: EnvironmentPalette,
    environment: EnvironmentKind,
    variant: int,
    rng: random.Random,
) -> None:
    margin_x = max(2, tile_width // 10)
    margin_y = max(2, tile_height // 10)
    cx = x0 + tile_width / 2.0
    cy = y0 + tile_height / 2.0

    if environment == "externo":
        mode = variant % 4
        if mode == 0:
            # Base hexagonal de terreno com textura orgânica
            poly = _hex_polygon(
                cx,
                cy,
                tile_width * 0.44,
                tile_height * 0.42,
            )
            draw.polygon(
                poly,
                fill=_jitter_color(palette.primary, rng, 12),
                outline=palette.border,
            )
            for _ in range(5):
                px = x0 + rng.randint(margin_x + 2, max(margin_x + 2, tile_width - margin_x - 2))
                py = y0 + rng.randint(margin_y + 2, max(margin_y + 2, tile_height - margin_y - 2))
                draw.rectangle(
                    (px, py, px + 1, py + 1),
                    fill=_jitter_color(palette.accent, rng, 14),
                )
        elif mode == 1:
            # Prop de vegetação / árvore com sombra transparente nas bordas
            draw.ellipse(
                (
                    x0 + margin_x,
                    y0 + int(tile_height * 0.65),
                    x0 + tile_width - margin_x,
                    y0 + tile_height - margin_y,
                ),
                fill=palette.shadow,
            )
            trunk_w = max(2, tile_width // 6)
            draw.rectangle(
                (
                    int(cx - trunk_w / 2),
                    int(cy),
                    int(cx + trunk_w / 2),
                    y0 + tile_height - margin_y - 1,
                ),
                fill=palette.prop_secondary,
            )
            draw.ellipse(
                (
                    x0 + margin_x,
                    y0 + margin_y,
                    x0 + tile_width - margin_x,
                    y0 + int(tile_height * 0.72),
                ),
                fill=_jitter_color(palette.prop_primary, rng, 14),
                outline=palette.border,
            )
        elif mode == 2:
            # Rocha / montanha
            peak = [
                (cx, y0 + margin_y),
                (x0 + tile_width - margin_x, y0 + tile_height - margin_y),
                (x0 + margin_x, y0 + tile_height - margin_y),
            ]
            draw.polygon(
                peak,
                fill=_jitter_color(palette.secondary, rng, 12),
                outline=palette.border,
            )
            cap = [
                (cx, y0 + margin_y),
                (cx + tile_width * 0.16, y0 + tile_height * 0.42),
                (cx - tile_width * 0.16, y0 + tile_height * 0.42),
            ]
            draw.polygon(cap, fill=palette.accent)
        else:
            # Estrada / fachada / marco
            draw.rounded_rectangle(
                (
                    x0 + margin_x,
                    y0 + margin_y,
                    x0 + tile_width - margin_x,
                    y0 + tile_height - margin_y,
                ),
                radius=max(2, min(tile_width, tile_height) // 6),
                fill=_jitter_color(palette.secondary, rng, 10),
                outline=palette.border,
            )
            draw.rectangle(
                (
                    x0 + int(tile_width * 0.3),
                    y0 + int(tile_height * 0.3),
                    x0 + int(tile_width * 0.7),
                    y0 + int(tile_height * 0.7),
                ),
                fill=_jitter_color(palette.accent, rng, 12),
            )
    else:
        mode = variant % 4
        if mode == 0:
            # Piso interno com tábuas / lajes e cantos transparentes
            draw.rounded_rectangle(
                (
                    x0 + margin_x,
                    y0 + margin_y,
                    x0 + tile_width - margin_x,
                    y0 + tile_height - margin_y,
                ),
                radius=max(2, min(tile_width, tile_height) // 8),
                fill=_jitter_color(palette.primary, rng, 10),
                outline=palette.border,
            )
            step = max(4, tile_height // 4)
            for offset in range(margin_y + step, tile_height - margin_y, step):
                draw.line(
                    (x0 + margin_x + 1, y0 + offset, x0 + tile_width - margin_x - 1, y0 + offset),
                    fill=palette.border,
                )
        elif mode == 1:
            # Parede interna em bloco
            draw.rectangle(
                (
                    x0 + margin_x,
                    y0 + margin_y,
                    x0 + tile_width - margin_x,
                    y0 + tile_height - margin_y,
                ),
                fill=_jitter_color(palette.secondary, rng, 10),
                outline=palette.border,
            )
            draw.rectangle(
                (
                    x0 + margin_x + 2,
                    y0 + margin_y + 2,
                    x0 + tile_width - margin_x - 2,
                    y0 + int(tile_height * 0.45),
                ),
                fill=_jitter_color(palette.prop_secondary, rng, 12),
            )
        elif mode == 2:
            # Tapete decorativo
            draw.rectangle(
                (
                    x0 + margin_x + 1,
                    y0 + margin_y + 2,
                    x0 + tile_width - margin_x - 1,
                    y0 + tile_height - margin_y - 2,
                ),
                fill=_jitter_color(palette.accent, rng, 10),
                outline=palette.border,
            )
            draw.rectangle(
                (
                    x0 + int(tile_width * 0.28),
                    y0 + int(tile_height * 0.28),
                    x0 + int(tile_width * 0.72),
                    y0 + int(tile_height * 0.72),
                ),
                outline=palette.prop_secondary,
            )
        else:
            # Mobília / prop interno
            draw.ellipse(
                (
                    x0 + margin_x + 1,
                    y0 + int(tile_height * 0.58),
                    x0 + tile_width - margin_x - 1,
                    y0 + tile_height - margin_y,
                ),
                fill=palette.shadow,
            )
            draw.rounded_rectangle(
                (
                    x0 + int(tile_width * 0.2),
                    y0 + int(tile_height * 0.22),
                    x0 + int(tile_width * 0.8),
                    y0 + int(tile_height * 0.74),
                ),
                radius=max(2, min(tile_width, tile_height) // 8),
                fill=_jitter_color(palette.prop_primary, rng, 12),
                outline=palette.border,
            )
            draw.ellipse(
                (
                    int(cx - 2),
                    int(cy - 2),
                    int(cx + 2),
                    int(cy + 2),
                ),
                fill=palette.prop_secondary,
            )


def generate_tileset(
    theme: str,
    environment: EnvironmentKind,
    *,
    tile_width: int = DEFAULT_TILE_WIDTH,
    tile_height: int = DEFAULT_TILE_HEIGHT,
    cols: int = 4,
    rows: int = 4,
    seed: int = DEFAULT_SEED,
) -> Image.Image:
    """Gera um spritesheet vertical PNG RGBA de tiles fixos."""
    _validate_dimensions(tile_width, tile_height, cols, rows)
    preset = get_theme_preset(theme)
    palette = preset.palette_for(environment)
    rng = random.Random(seed)

    image = Image.new("RGBA", (cols * tile_width, rows * tile_height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)

    variant = 0
    for row in range(rows):
        y0 = row * tile_height
        for col in range(cols):
            x0 = col * tile_width
            _draw_tile_cell(
                draw,
                x0,
                y0,
                tile_width,
                tile_height,
                palette,
                environment,
                variant,
                rng,
            )
            variant += 1

    return image


def generate_autotile(
    theme: str,
    environment: EnvironmentKind,
    *,
    tile_width: int = DEFAULT_TILE_WIDTH,
    tile_height: int = DEFAULT_TILE_HEIGHT,
    cols: int = AUTOTILE_GRID_COLS,
    rows: int = AUTOTILE_GRID_ROWS,
    seed: int = DEFAULT_SEED,
) -> Image.Image:
    """Gera uma folha PNG RGBA de autotile hexagonal de 6 vizinhos (bitmasks 0..63)."""
    _validate_dimensions(tile_width, tile_height, cols, rows)
    preset = get_theme_preset(theme)
    palette = preset.palette_for(environment)
    rng = random.Random(seed)

    image = Image.new("RGBA", (cols * tile_width, rows * tile_height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)

    # Direções angulares correspondentes aos 6 bits de core/autotile.py
    direction_angles: tuple[tuple[int, float], ...] = (
        (BIT_EAST, 0.0),
        (BIT_NORTHEAST, -60.0),
        (BIT_NORTHWEST, -120.0),
        (BIT_WEST, 180.0),
        (BIT_SOUTHWEST, 120.0),
        (BIT_SOUTHEAST, 60.0),
    )

    total_cells = cols * rows
    for cell_index in range(total_cells):
        mask = cell_index % 64
        row = cell_index // cols
        col = cell_index % cols
        x0 = col * tile_width
        y0 = row * tile_height
        cx = x0 + tile_width / 2.0
        cy = y0 + tile_height / 2.0
        rx = tile_width * 0.42
        ry = tile_height * 0.40

        fill_color = _jitter_color(palette.primary, rng, 10)
        poly = _hex_polygon(cx, cy, rx, ry)
        draw.polygon(poly, fill=fill_color)

        # Conecta os lados cujo bit está ativo e desenha borda nos lados desconectados
        connector_width = max(2, min(tile_width, tile_height) // 5)
        for bit, angle_deg in direction_angles:
            rad = math.radians(angle_deg)
            ex = cx + (tile_width * 0.46) * math.cos(rad)
            ey = cy + (tile_height * 0.46) * math.sin(rad)
            if mask & bit:
                draw.line(
                    (cx, cy, ex, ey),
                    fill=palette.secondary,
                    width=connector_width,
                )
            else:
                # Destaca a borda externa na direção sem vizinho
                bx = cx + (rx * 0.86) * math.cos(rad)
                by = cy + (ry * 0.86) * math.sin(rad)
                perp_rad = rad + math.pi / 2.0
                span = min(tile_width, tile_height) * 0.16
                p1 = (bx + span * math.cos(perp_rad), by + span * math.sin(perp_rad))
                p2 = (bx - span * math.cos(perp_rad), by - span * math.sin(perp_rad))
                draw.line((p1, p2), fill=palette.border, width=max(1, tile_width // 16))

        # Detalhe interno coerente com o ambiente
        detail_r = max(1.5, min(tile_width, tile_height) * 0.10)
        if environment == "interno":
            draw.rectangle(
                (cx - detail_r, cy - detail_r, cx + detail_r, cy + detail_r),
                fill=_jitter_color(palette.accent, rng, 12),
            )
        else:
            draw.ellipse(
                (cx - detail_r, cy - detail_r, cx + detail_r, cy + detail_r),
                fill=_jitter_color(palette.accent, rng, 12),
            )

    return image


def generate_asset_image(config: GenerationConfig) -> Image.Image:
    """Gera em memória a imagem PNG RGBA descrita por ``config``."""
    if config.kind == "tile":
        return generate_tileset(
            config.theme,
            config.environment,
            tile_width=config.tile_width,
            tile_height=config.tile_height,
            cols=config.cols,
            rows=config.rows,
            seed=config.seed,
        )
    if config.kind == "autotile":
        return generate_autotile(
            config.theme,
            config.environment,
            tile_width=config.tile_width,
            tile_height=config.tile_height,
            cols=config.cols,
            rows=config.rows,
            seed=config.seed,
        )
    raise ValueError(f"Tipo de asset inválido: {config.kind!r}.")


def generate_and_save_asset(
    config: GenerationConfig,
    assets_root: Path | str,
    *,
    allow_overwrite: bool = False,
) -> GeneratedAsset:
    """Gera o asset RGBA e salva em ``assets/tiles/`` ou ``assets/autotiles/``."""
    output_path = resolve_output_path(
        assets_root,
        config.kind,
        config.filename,
        allow_overwrite=allow_overwrite,
    )
    image = generate_asset_image(config)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    image.save(output_path, format="PNG")

    return GeneratedAsset(
        kind=config.kind,
        theme=config.theme,
        environment=config.environment,
        path=output_path,
        width=image.width,
        height=image.height,
        cols=config.cols,
        rows=config.rows,
        tile_width=config.tile_width,
        tile_height=config.tile_height,
        seed=config.seed,
    )


__all__ = [
    "ASSET_GEN_KINDS",
    "AUTOTILE_GRID_COLS",
    "AUTOTILE_GRID_ROWS",
    "AssetGenKind",
    "DEFAULT_SEED",
    "ENVIRONMENT_KINDS",
    "EnvironmentKind",
    "EnvironmentPalette",
    "GeneratedAsset",
    "GenerationConfig",
    "RGBA",
    "THEME_IDS",
    "THEME_PRESETS",
    "ThemeId",
    "ThemePreset",
    "generate_and_save_asset",
    "generate_asset_image",
    "generate_autotile",
    "generate_tileset",
    "get_theme_preset",
    "list_theme_presets",
    "resolve_output_path",
    "sanitize_asset_filename",
]
