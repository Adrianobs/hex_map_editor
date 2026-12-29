"""Canvas hexagonal interativo com projeção isométrica, camadas, Y-sorting, grade, zoom e pan."""

from __future__ import annotations

import math
from collections.abc import Iterable
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import (
    QColor,
    QFocusEvent,
    QImage,
    QKeyEvent,
    QMouseEvent,
    QPainter,
    QPaintEvent,
    QPen,
    QPixmap,
    QPolygonF,
    QWheelEvent,
)
from PySide6.QtWidgets import QWidget

from core.asset_catalog import AssetCatalog, AssetEntry, TileSlice, extract_tile_rgba
from core.hex_math import Orientation, hex_corners, hex_to_pixel, pixel_to_hex
from core.map_model import AssetKind, HexMap, MapLayer, PlacedTile

MIN_ZOOM: float = 0.25
MAX_ZOOM: float = 4.0
ZOOM_STEP_FACTOR: float = 1.15
YSORT_LAYER_IDS: frozenset[str] = frozenset({"objects", "overhead"})


def clamp_zoom(zoom: float) -> float:
    """Restringe o fator de zoom aos limites seguros ``[MIN_ZOOM, MAX_ZOOM]``."""
    return max(MIN_ZOOM, min(MAX_ZOOM, float(zoom)))


def world_to_screen_point(
    wx: float,
    wy: float,
    zoom: float,
    pan_x: float,
    pan_y: float,
) -> tuple[float, float]:
    """Converte um ponto em coordenadas de mundo para coordenadas de tela."""
    return (wx * zoom + pan_x, wy * zoom + pan_y)


def screen_to_world_point(
    sx: float,
    sy: float,
    zoom: float,
    pan_x: float,
    pan_y: float,
) -> tuple[float, float]:
    """Converte um ponto em coordenadas de tela para coordenadas de mundo."""
    return ((sx - pan_x) / zoom, (sy - pan_y) / zoom)


def zoom_around_point(
    current_zoom: float,
    pan_x: float,
    pan_y: float,
    target_zoom: float,
    anchor_x: float,
    anchor_y: float,
) -> tuple[float, float, float]:
    """Calcula ``(new_zoom, new_pan_x, new_pan_y)`` mantendo ``(anchor_x, anchor_y)`` fixo."""
    new_zoom = clamp_zoom(target_zoom)
    wx, wy = screen_to_world_point(anchor_x, anchor_y, current_zoom, pan_x, pan_y)
    new_pan_x = anchor_x - wx * new_zoom
    new_pan_y = anchor_y - wy * new_zoom
    return (new_zoom, new_pan_x, new_pan_y)


def compute_tile_world_rect(
    cx: float,
    cy: float,
    hex_size: float,
    tile: PlacedTile,
    sprite_size: tuple[int, int] | None = None,
) -> tuple[float, float, float, float]:
    """Calcula o retângulo ``(x, y, width, height)`` do tile no espaço de mundo.

    Respeita ``tile.scale`` (inclusive ``> 1.0``), ``offset_x``, ``offset_y`` e ``anchor``
    (``"center"`` ou ``"bottom_center"``).
    """
    base_w = 2.0 * hex_size
    if sprite_size is not None and sprite_size[0] > 0 and sprite_size[1] > 0:
        base_h = base_w * (sprite_size[1] / sprite_size[0])
    else:
        base_h = 2.0 * hex_size

    width = base_w * tile.scale
    height = base_h * tile.scale
    anchor_x = cx + tile.offset_x
    anchor_y = cy + tile.offset_y

    if tile.anchor == "bottom_center":
        x = anchor_x - width / 2.0
        y = anchor_y - height
    else:
        x = anchor_x - width / 2.0
        y = anchor_y - height / 2.0

    return (x, y, width, height)


def layer_uses_ysort(layer: MapLayer) -> bool:
    """Indica se a camada deve ordenar seus tiles por profundidade vertical (Y-sorting)."""
    if layer.id in YSORT_LAYER_IDS:
        return True
    return any(tile.anchor == "bottom_center" for tile in layer.tiles.values())


def get_layer_render_order(
    layer: MapLayer,
    hex_size: float,
    iso_y_scale: float,
    orientation: Orientation,
) -> list[tuple[tuple[int, int], PlacedTile]]:
    """Retorna os tiles da camada na ordem determinística de renderização.

    Camadas de objetos/alados usam Y-sorting pela posição Y da base
    (``world_y + offset_y``), com desempate determinístico por ``world_x + offset_x``,
    ``r`` e ``q``.
    """
    items = list(layer.tiles.items())
    if not layer_uses_ysort(layer):
        items.sort(key=lambda entry: (entry[0][1], entry[0][0]))
        return items

    def _ysort_key(
        entry: tuple[tuple[int, int], PlacedTile],
    ) -> tuple[float, float, int, int]:
        (q, r), tile = entry
        cx, cy = hex_to_pixel(q, r, hex_size, iso_y_scale, orientation)
        return (cy + tile.offset_y, cx + tile.offset_x, r, q)

    items.sort(key=_ysort_key)
    return items


def _fallback_color_for_tile(tile: PlacedTile) -> QColor:
    """Gera uma cor determinística para placeholder quando o sprite não está no catálogo."""
    seed = hash((tile.tileset_id, tile.tile_id, tile.autotile_mask))
    hue = abs(seed) % 360
    return QColor.fromHsv(hue, 140, 200, 210)


def _resolve_tile_pixmap_from_catalog(
    tile: PlacedTile,
    catalog: AssetCatalog | None,
    cache: dict[tuple[str, str, int], QPixmap],
) -> QPixmap | None:
    if catalog is None:
        return None

    asset_kind: AssetKind = (
        tile.asset_kind
        if tile.asset_kind is not None
        else ("autotile" if tile.autotile_mask is not None else "tile")
    )
    asset_file = tile.asset_file or tile.tileset_id

    entry: AssetEntry | None = catalog.get_entry(asset_kind, asset_file)
    if entry is None:
        return None

    if tile.tile_index is not None:
        target_index = tile.tile_index
    elif tile.autotile_mask is not None:
        target_index = tile.autotile_mask
    elif tile.tile_id.isdigit():
        target_index = int(tile.tile_id)
    else:
        target_index = 0

    tile_slice: TileSlice | None = catalog.get_tile_slice(
        asset_kind, asset_file, target_index
    )
    if tile_slice is None and entry.tiles:
        tile_slice = entry.tiles[target_index % len(entry.tiles)]
    if tile_slice is None:
        return None

    cache_key = (asset_kind, asset_file, tile_slice.tile_index)
    cached = cache.get(cache_key)
    if cached is not None:
        return cached

    rgba_bytes = extract_tile_rgba(entry, tile_slice)
    image = QImage(
        rgba_bytes,
        tile_slice.width,
        tile_slice.height,
        tile_slice.width * 4,
        QImage.Format.Format_RGBA8888,
    ).copy()
    pixmap = QPixmap.fromImage(image)
    cache[cache_key] = pixmap
    return pixmap


def render_map_to_image(
    map_data: HexMap,
    *,
    catalog: AssetCatalog | None = None,
    transparent_background: bool = True,
    background_color: QColor | None = None,
    include_grid: bool = False,
    padding: float = 8.0,
) -> QImage:
    """Renderiza os limites completos de ``map_data`` em uma ``QImage`` ARGB32."""
    hex_size = map_data.hex_size
    iso_y_scale = map_data.iso_y_scale
    orientation = map_data.orientation
    pixmap_cache: dict[tuple[str, str, int], QPixmap] = {}

    min_x = float("inf")
    min_y = float("inf")
    max_x = float("-inf")
    max_y = float("-inf")

    for r in range(map_data.height):
        for q in range(map_data.width):
            for vx, vy in hex_corners(q, r, hex_size, iso_y_scale, orientation):
                min_x = min(min_x, vx)
                min_y = min(min_y, vy)
                max_x = max(max_x, vx)
                max_y = max(max_y, vy)

    ordered_layers = sorted(
        enumerate(map_data.layers),
        key=lambda item: (item[1].z_index, item[0]),
    )

    for _, layer in ordered_layers:
        if not layer.visible or layer.opacity <= 0.0:
            continue
        for (q, r), tile in layer.tiles.items():
            cx, cy = hex_to_pixel(q, r, hex_size, iso_y_scale, orientation)
            pixmap = _resolve_tile_pixmap_from_catalog(tile, catalog, pixmap_cache)
            sprite_size = (
                (pixmap.width(), pixmap.height())
                if pixmap is not None and not pixmap.isNull()
                else None
            )
            rx, ry, rw, rh = compute_tile_world_rect(
                cx, cy, hex_size, tile, sprite_size
            )
            min_x = min(min_x, rx)
            min_y = min(min_y, ry)
            max_x = max(max_x, rx + rw)
            max_y = max(max_y, ry + rh)

    if not math.isfinite(min_x) or not math.isfinite(min_y):
        min_x = min_y = 0.0
        max_x = max_y = hex_size * 2.0

    pad = max(0.0, float(padding))
    origin_x = min_x - pad
    origin_y = min_y - pad
    img_w = max(1, math.ceil(max_x - min_x + 2.0 * pad))
    img_h = max(1, math.ceil(max_y - min_y + 2.0 * pad))

    image = QImage(img_w, img_h, QImage.Format.Format_ARGB32)
    if transparent_background:
        image.fill(Qt.GlobalColor.transparent)
    else:
        bg = (
            QColor(background_color)
            if background_color is not None and background_color.isValid()
            else QColor(30, 32, 38, 255)
        )
        bg.setAlpha(255)
        image.fill(bg)

    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)

    for _, layer in ordered_layers:
        if not layer.visible or layer.opacity <= 0.0:
            continue
        painter.save()
        painter.setOpacity(layer.opacity)
        for (q, r), tile in get_layer_render_order(
            layer, hex_size, iso_y_scale, orientation
        ):
            cx, cy = hex_to_pixel(q, r, hex_size, iso_y_scale, orientation)
            pixmap = _resolve_tile_pixmap_from_catalog(tile, catalog, pixmap_cache)
            sprite_size = (
                (pixmap.width(), pixmap.height())
                if pixmap is not None and not pixmap.isNull()
                else None
            )
            rx, ry, rw, rh = compute_tile_world_rect(
                cx, cy, hex_size, tile, sprite_size
            )
            target_rect = QRectF(rx - origin_x, ry - origin_y, rw, rh)
            if pixmap is not None and not pixmap.isNull():
                painter.drawPixmap(target_rect, pixmap, QRectF(pixmap.rect()))
            else:
                painter.setPen(QPen(QColor(255, 255, 255, 110), 1.0))
                painter.setBrush(_fallback_color_for_tile(tile))
                painter.drawRoundedRect(target_rect, 4.0, 4.0)
        painter.restore()

    if include_grid:
        painter.save()
        painter.setPen(QPen(QColor(220, 225, 235, 120), 1.0))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        for r in range(map_data.height):
            for q in range(map_data.width):
                corners = hex_corners(q, r, hex_size, iso_y_scale, orientation)
                polygon = QPolygonF(
                    [QPointF(vx - origin_x, vy - origin_y) for vx, vy in corners]
                )
                painter.drawPolygon(polygon)
        painter.restore()

    painter.end()
    return image


def export_map_to_png(
    map_data: HexMap,
    path: str | Path,
    *,
    catalog: AssetCatalog | None = None,
    transparent_background: bool = True,
    background_color: QColor | None = None,
    include_grid: bool = False,
    padding: float = 8.0,
) -> Path:
    """Renderiza e salva o mapa completo em um arquivo PNG."""
    image = render_map_to_image(
        map_data,
        catalog=catalog,
        transparent_background=transparent_background,
        background_color=background_color,
        include_grid=include_grid,
        padding=padding,
    )
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    if not image.save(str(target), "PNG"):
        raise OSError(f"Falha ao salvar imagem PNG em {target}.")
    return target


class HexMapCanvas(QWidget):
    """Widget interativo para renderização e navegação de mapas hexagonais."""

    hovered_hex_changed = Signal(object)
    hex_hovered = Signal(object)
    hex_pressed = Signal(int, int, int)
    hex_moved = Signal(int, int, int)
    hex_released = Signal(int, int, int)
    hex_clicked = Signal(int, int, int)
    alt_hex_pressed = Signal(int, int)
    focus_lost = Signal()
    grid_visibility_changed = Signal(bool)
    camera_changed = Signal(float, float, float)
    selected_region_changed = Signal(object)
    escape_pressed = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("hex_map_canvas")
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

        self._map_data: HexMap | None = None
        self._catalog: AssetCatalog | None = None
        self._pixmap_cache: dict[tuple[str, str, int], QPixmap] = {}

        self._zoom: float = 1.0
        self._pan_x: float = 0.0
        self._pan_y: float = 0.0
        self._show_grid: bool = True

        self._hovered_hex: tuple[int, int] | None = None
        self._selected_hex: tuple[int, int] | None = None
        self._selection_mode_enabled: bool = False
        self._selected_region: set[tuple[int, int]] = set()
        self._is_selecting_region: bool = False
        self._selection_start_pos: QPointF | None = None
        self._selection_current_pos: QPointF | None = None
        self._paste_preview_tiles: list[tuple[tuple[int, int], PlacedTile]] = []
        self._space_pressed: bool = False
        self._is_panning: bool = False
        self._last_pan_pos: QPointF | None = None
        self._press_hex: tuple[int, int] | None = None
        self._press_button: int | None = None

    @property
    def map_data(self) -> HexMap | None:
        return self._map_data

    @property
    def asset_catalog(self) -> AssetCatalog | None:
        return self._catalog

    @property
    def zoom(self) -> float:
        return self._zoom

    @property
    def pan_x(self) -> float:
        return self._pan_x

    @property
    def pan_y(self) -> float:
        return self._pan_y

    @property
    def show_grid(self) -> bool:
        return self._show_grid

    @property
    def hovered_hex(self) -> tuple[int, int] | None:
        return self._hovered_hex

    @property
    def selected_hex(self) -> tuple[int, int] | None:
        return self._selected_hex

    @property
    def selected_region(self) -> frozenset[tuple[int, int]]:
        return frozenset(self._selected_region)

    @property
    def selection_mode_enabled(self) -> bool:
        return self._selection_mode_enabled

    def set_selection_mode(self, enabled: bool) -> None:
        """Ativa ou desativa o modo de seleção retangular de região."""
        new_state = bool(enabled)
        if self._selection_mode_enabled == new_state:
            return
        self._selection_mode_enabled = new_state
        if not new_state and self._is_selecting_region:
            self._is_selecting_region = False
            self._selection_start_pos = None
            self._selection_current_pos = None
            self.update()

    def set_selected_region(self, coords: Iterable[tuple[int, int]]) -> None:
        """Define explicitamente o conjunto de células selecionadas no canvas."""
        normalized: set[tuple[int, int]] = set()
        for q, r in coords:
            iq, ir = int(q), int(r)
            if self._map_data is None or (
                0 <= iq < self._map_data.width and 0 <= ir < self._map_data.height
            ):
                normalized.add((iq, ir))
        if normalized == self._selected_region:
            return
        self._selected_region = normalized
        self.selected_region_changed.emit(frozenset(self._selected_region))
        self.update()

    def clear_selected_region(self) -> None:
        """Limpa a seleção atual de região e eventual arraste em andamento."""
        changed = bool(self._selected_region) or self._is_selecting_region
        self._selected_region.clear()
        self._is_selecting_region = False
        self._selection_start_pos = None
        self._selection_current_pos = None
        if changed:
            self.selected_region_changed.emit(frozenset())
            self.update()

    def set_paste_preview(
        self,
        targets: list[tuple[tuple[int, int], PlacedTile]] | None,
    ) -> None:
        """Define os tiles de pré-visualização translúcida (ghost preview)."""
        new_targets = list(targets) if targets else []
        if new_targets == self._paste_preview_tiles:
            return
        self._paste_preview_tiles = new_targets
        self.update()

    def clear_paste_preview(self) -> None:
        """Remove o ghost preview de colagem do canvas."""
        if not self._paste_preview_tiles:
            return
        self._paste_preview_tiles.clear()
        self.update()

    def set_selected_hex(self, coord: tuple[int, int] | None) -> None:
        """Define o hexágono selecionado para destaque visual sutil no canvas."""
        normalized = (int(coord[0]), int(coord[1])) if coord is not None else None
        if self._selected_hex == normalized:
            return
        self._selected_hex = normalized
        self.update()

    def set_map(self, map_data: HexMap | None) -> None:
        """Define o mapa ativo a ser renderizado no canvas."""
        self._map_data = map_data
        self._selected_hex = None
        self._selected_region.clear()
        self._is_selecting_region = False
        self._selection_start_pos = None
        self._selection_current_pos = None
        self._paste_preview_tiles.clear()
        self.update()

    def set_asset_catalog(self, catalog: AssetCatalog | None) -> None:
        """Define o catálogo de assets e invalida o cache de ``QPixmap``."""
        self._catalog = catalog
        self._pixmap_cache.clear()
        self.update()

    def set_catalog(self, catalog: AssetCatalog | None) -> None:
        """Alias para ``set_asset_catalog``."""
        self.set_asset_catalog(catalog)

    def set_show_grid(self, visible: bool) -> None:
        """Define a visibilidade da grade hexagonal."""
        new_state = bool(visible)
        if self._show_grid == new_state:
            return
        self._show_grid = new_state
        self.grid_visibility_changed.emit(self._show_grid)
        self.update()

    def toggle_grid(self) -> bool:
        """Alterna a visibilidade da grade hexagonal e retorna o novo estado."""
        self.set_show_grid(not self._show_grid)
        return self._show_grid

    def set_zoom(self, zoom: float, anchor: QPointF | None = None) -> None:
        """Altera o zoom respeitando limites e mantendo ``anchor`` fixo quando informado."""
        if anchor is None:
            anchor = QPointF(self.width() / 2.0, self.height() / 2.0)
        new_zoom, new_pan_x, new_pan_y = zoom_around_point(
            self._zoom,
            self._pan_x,
            self._pan_y,
            zoom,
            anchor.x(),
            anchor.y(),
        )
        if (
            new_zoom == self._zoom
            and new_pan_x == self._pan_x
            and new_pan_y == self._pan_y
        ):
            return
        self._zoom = new_zoom
        self._pan_x = new_pan_x
        self._pan_y = new_pan_y
        self.camera_changed.emit(self._zoom, self._pan_x, self._pan_y)
        self.update()

    def set_pan(self, pan_x: float, pan_y: float) -> None:
        """Define o deslocamento da câmera em pixels de tela."""
        new_x = float(pan_x)
        new_y = float(pan_y)
        if new_x == self._pan_x and new_y == self._pan_y:
            return
        self._pan_x = new_x
        self._pan_y = new_y
        self.camera_changed.emit(self._zoom, self._pan_x, self._pan_y)
        self.update()

    def reset_camera(self) -> None:
        """Restaura zoom para ``1.0`` e pan para ``(0.0, 0.0)``."""
        if self._zoom == 1.0 and self._pan_x == 0.0 and self._pan_y == 0.0:
            return
        self._zoom = 1.0
        self._pan_x = 0.0
        self._pan_y = 0.0
        self.camera_changed.emit(self._zoom, self._pan_x, self._pan_y)
        self.update()

    def reset_view(self) -> None:
        """Alias para ``reset_camera``."""
        self.reset_camera()

    def world_to_screen(self, wx: float, wy: float) -> QPointF:
        """Converte coordenada de mundo para coordenada de tela."""
        sx, sy = world_to_screen_point(wx, wy, self._zoom, self._pan_x, self._pan_y)
        return QPointF(sx, sy)

    def screen_to_world(self, sx: float, sy: float) -> tuple[float, float]:
        """Converte coordenada de tela para coordenada de mundo."""
        return screen_to_world_point(sx, sy, self._zoom, self._pan_x, self._pan_y)

    def screen_to_hex(self, sx: float, sy: float) -> tuple[int, int]:
        """Converte coordenada de tela para coordenada axial ``(q, r)``."""
        wx, wy = self.screen_to_world(sx, sy)
        hex_size, iso_y_scale, orientation = self._map_geometry()
        return pixel_to_hex(wx, wy, hex_size, iso_y_scale, orientation)

    def hex_to_screen(self, q: int, r: int) -> QPointF:
        """Converte coordenada axial ``(q, r)`` para o centro do hexágono em tela."""
        hex_size, iso_y_scale, orientation = self._map_geometry()
        wx, wy = hex_to_pixel(q, r, hex_size, iso_y_scale, orientation)
        return self.world_to_screen(wx, wy)

    def get_render_order(
        self,
        layer: MapLayer,
    ) -> list[tuple[tuple[int, int], PlacedTile]]:
        """Retorna a ordem de renderização dos tiles de ``layer`` com a geometria atual."""
        hex_size, iso_y_scale, orientation = self._map_geometry()
        return get_layer_render_order(layer, hex_size, iso_y_scale, orientation)

    def _map_geometry(self) -> tuple[float, float, Orientation]:
        if self._map_data is None:
            return (32.0, 0.7, "pointy_top")
        return (
            self._map_data.hex_size,
            self._map_data.iso_y_scale,
            self._map_data.orientation,
        )

    def _resolve_tile_pixmap(self, tile: PlacedTile) -> QPixmap | None:
        if self._catalog is None:
            return None

        asset_kind: AssetKind = (
            tile.asset_kind
            if tile.asset_kind is not None
            else ("autotile" if tile.autotile_mask is not None else "tile")
        )
        asset_file = tile.asset_file or tile.tileset_id

        entry: AssetEntry | None = self._catalog.get_entry(asset_kind, asset_file)
        if entry is None:
            return None

        if tile.tile_index is not None:
            target_index = tile.tile_index
        elif tile.autotile_mask is not None:
            target_index = tile.autotile_mask
        elif tile.tile_id.isdigit():
            target_index = int(tile.tile_id)
        else:
            target_index = 0

        tile_slice: TileSlice | None = self._catalog.get_tile_slice(
            asset_kind, asset_file, target_index
        )
        if tile_slice is None and entry.tiles:
            tile_slice = entry.tiles[target_index % len(entry.tiles)]
        if tile_slice is None:
            return None

        cache_key = (asset_kind, asset_file, tile_slice.tile_index)
        cached = self._pixmap_cache.get(cache_key)
        if cached is not None:
            return cached

        rgba_bytes = extract_tile_rgba(entry, tile_slice)
        image = QImage(
            rgba_bytes,
            tile_slice.width,
            tile_slice.height,
            tile_slice.width * 4,
            QImage.Format.Format_RGBA8888,
        ).copy()
        pixmap = QPixmap.fromImage(image)
        self._pixmap_cache[cache_key] = pixmap
        return pixmap

    def _update_hovered_hex(self, pos: QPointF | None) -> None:
        new_hex: tuple[int, int] | None = (
            self.screen_to_hex(pos.x(), pos.y()) if pos is not None else None
        )
        if new_hex == self._hovered_hex:
            return
        self._hovered_hex = new_hex
        self.hovered_hex_changed.emit(new_hex)
        self.hex_hovered.emit(new_hex)
        self.update()

    def paintEvent(self, event: QPaintEvent) -> None:  # noqa: N802
        del event
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)

        painter.fillRect(self.rect(), QColor(30, 32, 38))

        if self._map_data is None:
            painter.end()
            return

        hex_size, iso_y_scale, orientation = self._map_geometry()
        ordered_layers = sorted(
            enumerate(self._map_data.layers),
            key=lambda item: (item[1].z_index, item[0]),
        )

        for _, layer in ordered_layers:
            if not layer.visible or layer.opacity <= 0.0:
                continue
            painter.save()
            painter.setOpacity(layer.opacity)
            for (q, r), tile in self.get_render_order(layer):
                cx, cy = hex_to_pixel(q, r, hex_size, iso_y_scale, orientation)
                pixmap = self._resolve_tile_pixmap(tile)
                sprite_size = (
                    (pixmap.width(), pixmap.height())
                    if pixmap is not None and not pixmap.isNull()
                    else None
                )
                rx, ry, rw, rh = compute_tile_world_rect(
                    cx, cy, hex_size, tile, sprite_size
                )
                top_left = self.world_to_screen(rx, ry)
                target_rect = QRectF(
                    top_left.x(),
                    top_left.y(),
                    rw * self._zoom,
                    rh * self._zoom,
                )
                if pixmap is not None and not pixmap.isNull():
                    painter.drawPixmap(target_rect, pixmap, QRectF(pixmap.rect()))
                else:
                    painter.setPen(QPen(QColor(255, 255, 255, 110), 1.0))
                    painter.setBrush(_fallback_color_for_tile(tile))
                    painter.drawRoundedRect(target_rect, 4.0, 4.0)
            painter.restore()

        if self._show_grid:
            painter.save()
            painter.setPen(QPen(QColor(220, 225, 235, 90), 1.0))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            for r in range(self._map_data.height):
                for q in range(self._map_data.width):
                    corners = hex_corners(q, r, hex_size, iso_y_scale, orientation)
                    polygon = QPolygonF(
                        [self.world_to_screen(vx, vy) for vx, vy in corners]
                    )
                    painter.drawPolygon(polygon)
            painter.restore()

        if self._selected_region:
            painter.save()
            painter.setPen(QPen(QColor(70, 175, 255, 215), 2.0))
            painter.setBrush(QColor(70, 175, 255, 55))
            for sq, sr in sorted(self._selected_region):
                corners = hex_corners(sq, sr, hex_size, iso_y_scale, orientation)
                polygon = QPolygonF(
                    [self.world_to_screen(vx, vy) for vx, vy in corners]
                )
                painter.drawPolygon(polygon)
            painter.restore()

        if self._paste_preview_tiles:
            painter.save()
            painter.setOpacity(0.5)
            for (pq, pr), tile in self._paste_preview_tiles:
                if not (
                    0 <= pq < self._map_data.width and 0 <= pr < self._map_data.height
                ):
                    continue
                cx, cy = hex_to_pixel(pq, pr, hex_size, iso_y_scale, orientation)
                pixmap = self._resolve_tile_pixmap(tile)
                sprite_size = (
                    (pixmap.width(), pixmap.height())
                    if pixmap is not None and not pixmap.isNull()
                    else None
                )
                rx, ry, rw, rh = compute_tile_world_rect(
                    cx, cy, hex_size, tile, sprite_size
                )
                top_left = self.world_to_screen(rx, ry)
                target_rect = QRectF(
                    top_left.x(),
                    top_left.y(),
                    rw * self._zoom,
                    rh * self._zoom,
                )
                if pixmap is not None and not pixmap.isNull():
                    painter.drawPixmap(target_rect, pixmap, QRectF(pixmap.rect()))
                else:
                    painter.setPen(QPen(QColor(130, 235, 170, 200), 1.5))
                    painter.setBrush(_fallback_color_for_tile(tile))
                    painter.drawRoundedRect(target_rect, 4.0, 4.0)
            painter.restore()

        if (
            self._is_selecting_region
            and self._selection_start_pos is not None
            and self._selection_current_pos is not None
        ):
            selection_rect = QRectF(
                self._selection_start_pos, self._selection_current_pos
            ).normalized()
            painter.save()
            pen = QPen(QColor(110, 210, 255, 235), 1.5, Qt.PenStyle.DashLine)
            painter.setPen(pen)
            painter.setBrush(QColor(110, 210, 255, 35))
            painter.drawRect(selection_rect)
            painter.restore()

        if self._selected_hex is not None:
            sq, sr = self._selected_hex
            corners = hex_corners(sq, sr, hex_size, iso_y_scale, orientation)
            polygon = QPolygonF([self.world_to_screen(vx, vy) for vx, vy in corners])
            painter.save()
            painter.setPen(QPen(QColor(80, 210, 255, 235), 2.5))
            painter.setBrush(QColor(80, 210, 255, 30))
            painter.drawPolygon(polygon)
            painter.restore()

        if self._hovered_hex is not None:
            hq, hr = self._hovered_hex
            corners = hex_corners(hq, hr, hex_size, iso_y_scale, orientation)
            polygon = QPolygonF([self.world_to_screen(vx, vy) for vx, vy in corners])
            painter.save()
            painter.setPen(QPen(QColor(255, 220, 90, 220), 2.0))
            painter.setBrush(QColor(255, 220, 90, 35))
            painter.drawPolygon(polygon)
            painter.restore()

        painter.end()

    def wheelEvent(self, event: QWheelEvent) -> None:  # noqa: N802
        delta_y = event.angleDelta().y()
        if delta_y == 0:
            event.ignore()
            return
        steps = delta_y / 120.0
        target_zoom = self._zoom * (ZOOM_STEP_FACTOR**steps)
        self.set_zoom(target_zoom, anchor=event.position())
        event.accept()

    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        pos = event.position()
        button = event.button()
        if button == Qt.MouseButton.MiddleButton or (
            button == Qt.MouseButton.LeftButton and self._space_pressed
        ):
            self._is_panning = True
            self._last_pan_pos = pos
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
            event.accept()
            return

        self._update_hovered_hex(pos)
        q, r = self.screen_to_hex(pos.x(), pos.y())
        if button == Qt.MouseButton.LeftButton and bool(
            event.modifiers() & Qt.KeyboardModifier.AltModifier
        ):
            self.alt_hex_pressed.emit(q, r)
            event.accept()
            return
        button_value = int(button.value)
        self._press_hex = (q, r)
        self._press_button = button_value
        if self._selection_mode_enabled and button == Qt.MouseButton.LeftButton:
            self._is_selecting_region = True
            self._selection_start_pos = pos
            self._selection_current_pos = pos
            if self._map_data is not None and (
                0 <= q < self._map_data.width and 0 <= r < self._map_data.height
            ):
                self.set_selected_region([(q, r)])
            else:
                self.set_selected_region([])
        self.hex_pressed.emit(q, r, button_value)
        event.accept()

    def _update_region_from_drag(self) -> None:
        if (
            self._map_data is None
            or self._selection_start_pos is None
            or self._selection_current_pos is None
        ):
            return
        rect = QRectF(
            self._selection_start_pos, self._selection_current_pos
        ).normalized()
        selected: list[tuple[int, int]] = []
        for r in range(self._map_data.height):
            for q in range(self._map_data.width):
                center = self.hex_to_screen(q, r)
                if rect.contains(center):
                    selected.append((q, r))
        if not selected:
            q, r = self.screen_to_hex(
                self._selection_current_pos.x(), self._selection_current_pos.y()
            )
            if 0 <= q < self._map_data.width and 0 <= r < self._map_data.height:
                selected.append((q, r))
        self.set_selected_region(selected)
        self.update()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        pos = event.position()
        if self._is_panning and self._last_pan_pos is not None:
            delta = pos - self._last_pan_pos
            self._last_pan_pos = pos
            self.set_pan(self._pan_x + delta.x(), self._pan_y + delta.y())
            event.accept()
            return

        self._update_hovered_hex(pos)
        if self._is_selecting_region and bool(
            event.buttons() & Qt.MouseButton.LeftButton
        ):
            self._selection_current_pos = pos
            self._update_region_from_drag()
            event.accept()
            return
        buttons_value = int(event.buttons().value)
        if buttons_value != 0:
            q, r = self.screen_to_hex(pos.x(), pos.y())
            self.hex_moved.emit(q, r, buttons_value)
        event.accept()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        pos = event.position()
        if self._is_panning:
            self._is_panning = False
            self._last_pan_pos = None
            self.setCursor(
                Qt.CursorShape.OpenHandCursor
                if self._space_pressed
                else Qt.CursorShape.ArrowCursor
            )
            event.accept()
            return

        if self._is_selecting_region and event.button() == Qt.MouseButton.LeftButton:
            self._selection_current_pos = pos
            self._update_region_from_drag()
            self._is_selecting_region = False
            self._selection_start_pos = None
            self._selection_current_pos = None
            self.update()

        q, r = self.screen_to_hex(pos.x(), pos.y())
        button_value = int(event.button().value)
        self.hex_released.emit(q, r, button_value)
        if self._press_hex == (q, r) and self._press_button == button_value:
            self.hex_clicked.emit(q, r, button_value)
        self._press_hex = None
        self._press_button = None
        event.accept()

    def leaveEvent(self, event: object) -> None:  # noqa: N802
        del event
        self._update_hovered_hex(None)

    def focusOutEvent(self, event: QFocusEvent) -> None:  # noqa: N802
        self.focus_lost.emit()
        super().focusOutEvent(event)

    def keyPressEvent(self, event: QKeyEvent) -> None:  # noqa: N802
        if event.key() == Qt.Key.Key_Space and not event.isAutoRepeat():
            self._space_pressed = True
            if not self._is_panning:
                self.setCursor(Qt.CursorShape.OpenHandCursor)
            event.accept()
            return
        if event.key() == Qt.Key.Key_G and not event.isAutoRepeat():
            self.toggle_grid()
            event.accept()
            return
        if event.key() == Qt.Key.Key_Escape and not event.isAutoRepeat():
            self.clear_selected_region()
            self.clear_paste_preview()
            self.escape_pressed.emit()
            event.accept()
            return
        super().keyPressEvent(event)

    def keyReleaseEvent(self, event: QKeyEvent) -> None:  # noqa: N802
        if event.key() == Qt.Key.Key_Space and not event.isAutoRepeat():
            self._space_pressed = False
            if not self._is_panning:
                self.setCursor(Qt.CursorShape.ArrowCursor)
            event.accept()
            return
        super().keyReleaseEvent(event)
