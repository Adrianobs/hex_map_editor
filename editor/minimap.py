"""Minimapa interativo com prévia do mapa hexagonal e navegação da câmera."""

from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QMouseEvent, QPainter, QPaintEvent, QPen, QPolygonF
from PySide6.QtWidgets import QWidget

from core.hex_math import hex_corners, hex_to_pixel
from core.map_model import HexMap, PlacedTile


def compute_map_world_bounds(hex_map: HexMap) -> tuple[float, float, float, float]:
    """Calcula o bounding box ``(min_x, min_y, max_x, max_y)`` do mapa no espaço de mundo."""
    min_x = float("inf")
    min_y = float("inf")
    max_x = float("-inf")
    max_y = float("-inf")

    for r in range(hex_map.height):
        for q in range(hex_map.width):
            for vx, vy in hex_corners(
                q,
                r,
                hex_map.hex_size,
                hex_map.iso_y_scale,
                hex_map.orientation,
            ):
                if vx < min_x:
                    min_x = vx
                if vy < min_y:
                    min_y = vy
                if vx > max_x:
                    max_x = vx
                if vy > max_y:
                    max_y = vy

    if min_x == float("inf"):
        return (0.0, 0.0, 1.0, 1.0)
    return (min_x, min_y, max_x, max_y)


def compute_minimap_transform(
    bounds: tuple[float, float, float, float],
    widget_width: float,
    widget_height: float,
    padding: float = 6.0,
) -> tuple[float, float, float]:
    """Calcula ``(scale, offset_x, offset_y)`` para encaixar o mapa proporcionalmente."""
    min_x, min_y, max_x, max_y = bounds
    world_w = max(1e-6, max_x - min_x)
    world_h = max(1e-6, max_y - min_y)
    avail_w = max(1.0, widget_width - 2.0 * padding)
    avail_h = max(1.0, widget_height - 2.0 * padding)
    scale = min(avail_w / world_w, avail_h / world_h)
    offset_x = (widget_width - world_w * scale) / 2.0
    offset_y = (widget_height - world_h * scale) / 2.0
    return (scale, offset_x, offset_y)


def world_to_minimap_point(
    wx: float,
    wy: float,
    bounds: tuple[float, float, float, float],
    scale: float,
    offset_x: float,
    offset_y: float,
) -> tuple[float, float]:
    """Converte ponto de mundo para coordenadas de widget no minimapa."""
    min_x, min_y, _, _ = bounds
    return (
        offset_x + (wx - min_x) * scale,
        offset_y + (wy - min_y) * scale,
    )


def minimap_to_world_point(
    mx: float,
    my: float,
    bounds: tuple[float, float, float, float],
    scale: float,
    offset_x: float,
    offset_y: float,
) -> tuple[float, float]:
    """Converte coordenadas de widget no minimapa para ponto de mundo."""
    min_x, min_y, _, _ = bounds
    safe_scale = max(1e-9, scale)
    return (
        min_x + (mx - offset_x) / safe_scale,
        min_y + (my - offset_y) / safe_scale,
    )


def compute_pan_for_world_center(
    wx: float,
    wy: float,
    canvas_width: float,
    canvas_height: float,
    zoom: float,
) -> tuple[float, float]:
    """Calcula ``(pan_x, pan_y)`` para centralizar ``(wx, wy)`` na viewport do canvas."""
    return (
        canvas_width / 2.0 - wx * zoom,
        canvas_height / 2.0 - wy * zoom,
    )


def _tile_preview_color(tile: PlacedTile) -> QColor:
    seed = hash((tile.tileset_id, tile.tile_id, tile.asset_file, tile.tile_index))
    hue = abs(seed) % 360
    return QColor.fromHsv(hue, 150, 210, 235)


class MinimapWidget(QWidget):
    """Prévia reduzida e clicável do mapa hexagonal ativo."""

    world_center_requested = Signal(float, float)
    pan_requested = Signal(float, float)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("minimap_widget")
        self.setMinimumHeight(110)

        self._map_data: HexMap | None = None
        self._world_bounds: tuple[float, float, float, float] = (0.0, 0.0, 1.0, 1.0)
        self._viewport_world_rect: tuple[float, float, float, float] | None = None
        self._canvas_zoom: float = 1.0
        self._canvas_size: tuple[int, int] | None = None
        self._is_dragging: bool = False

    @property
    def map_data(self) -> HexMap | None:
        return self._map_data

    @property
    def world_bounds(self) -> tuple[float, float, float, float]:
        return self._world_bounds

    @property
    def viewport_world_rect(self) -> tuple[float, float, float, float] | None:
        return self._viewport_world_rect

    def set_map(self, map_data: HexMap | None) -> None:
        """Define o mapa ativo exibido no minimapa."""
        self._map_data = map_data
        if map_data is not None:
            self._world_bounds = compute_map_world_bounds(map_data)
        else:
            self._world_bounds = (0.0, 0.0, 1.0, 1.0)
        self.update()

    def set_viewport(
        self,
        world_rect: tuple[float, float, float, float] | None,
        *,
        zoom: float = 1.0,
        canvas_size: tuple[int, int] | None = None,
    ) -> None:
        """Atualiza o retângulo visível do canvas em coordenadas de mundo."""
        self._viewport_world_rect = world_rect
        self._canvas_zoom = float(zoom)
        if canvas_size is not None:
            self._canvas_size = canvas_size
        self.update()

    def refresh(self) -> None:
        """Solicita redesenho do minimapa."""
        self.update()

    def _current_transform(self) -> tuple[float, float, float]:
        return compute_minimap_transform(
            self._world_bounds,
            float(self.width()),
            float(self.height()),
        )

    def viewport_widget_rect(self) -> QRectF | None:
        """Retorna o retângulo da viewport projetado em coordenadas do widget."""
        if self._viewport_world_rect is None:
            return None
        vx0, vy0, vx1, vy1 = self._viewport_world_rect
        scale, off_x, off_y = self._current_transform()
        x0, y0 = world_to_minimap_point(vx0, vy0, self._world_bounds, scale, off_x, off_y)
        x1, y1 = world_to_minimap_point(vx1, vy1, self._world_bounds, scale, off_x, off_y)
        return QRectF(min(x0, x1), min(y0, y1), abs(x1 - x0), abs(y1 - y0))

    def _emit_navigation_at(self, pos: QPointF) -> None:
        if self._map_data is None:
            return
        scale, off_x, off_y = self._current_transform()
        wx, wy = minimap_to_world_point(
            pos.x(),
            pos.y(),
            self._world_bounds,
            scale,
            off_x,
            off_y,
        )
        self.world_center_requested.emit(wx, wy)
        if self._canvas_size is not None:
            pan_x, pan_y = compute_pan_for_world_center(
                wx,
                wy,
                float(self._canvas_size[0]),
                float(self._canvas_size[1]),
                self._canvas_zoom,
            )
            self.pan_requested.emit(pan_x, pan_y)

    def paintEvent(self, event: QPaintEvent) -> None:  # noqa: N802
        del event
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.fillRect(self.rect(), QColor(22, 24, 30))

        if self._map_data is None:
            painter.end()
            return

        scale, off_x, off_y = self._current_transform()
        bounds = self._world_bounds
        min_x, min_y, max_x, max_y = bounds

        # Contorno da área do mapa
        bg_x0, bg_y0 = world_to_minimap_point(min_x, min_y, bounds, scale, off_x, off_y)
        bg_x1, bg_y1 = world_to_minimap_point(max_x, max_y, bounds, scale, off_x, off_y)
        painter.setPen(QPen(QColor(80, 86, 100, 140), 1.0))
        painter.setBrush(QColor(34, 37, 46))
        painter.drawRect(QRectF(bg_x0, bg_y0, bg_x1 - bg_x0, bg_y1 - bg_y0))

        # Camadas respeitando z_index, visible e opacity
        ordered_layers = sorted(
            enumerate(self._map_data.layers),
            key=lambda item: (item[1].z_index, item[0]),
        )
        hex_size = self._map_data.hex_size
        iso_y_scale = self._map_data.iso_y_scale
        orientation = self._map_data.orientation

        for _, layer in ordered_layers:
            if not layer.visible or layer.opacity <= 0.0 or not layer.tiles:
                continue
            painter.save()
            painter.setOpacity(layer.opacity)
            painter.setPen(Qt.PenStyle.NoPen)
            for (q, r), tile in layer.tiles.items():
                painter.setBrush(_tile_preview_color(tile))
                corners = hex_corners(q, r, hex_size, iso_y_scale, orientation)
                poly = QPolygonF(
                    [
                        QPointF(
                            *world_to_minimap_point(vx, vy, bounds, scale, off_x, off_y)
                        )
                        for vx, vy in corners
                    ]
                )
                painter.drawPolygon(poly)
            painter.restore()

        # Se não houver tiles, desenha pontos sutis para indicar a grade isométrica
        if all(not layer.tiles for layer in self._map_data.layers):
            painter.save()
            painter.setPen(QPen(QColor(110, 118, 135, 90), 1.0))
            for r in range(self._map_data.height):
                for q in range(self._map_data.width):
                    cx, cy = hex_to_pixel(q, r, hex_size, iso_y_scale, orientation)
                    mx, my = world_to_minimap_point(cx, cy, bounds, scale, off_x, off_y)
                    painter.drawPoint(QPointF(mx, my))
            painter.restore()

        # Retângulo da viewport atual do canvas
        vp_rect = self.viewport_widget_rect()
        if vp_rect is not None:
            painter.save()
            painter.setPen(QPen(QColor(80, 210, 255, 225), 1.5))
            painter.setBrush(QColor(80, 210, 255, 35))
            painter.drawRect(vp_rect)
            painter.restore()

        painter.end()

    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self._is_dragging = True
            self._emit_navigation_at(event.position())
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if self._is_dragging and bool(event.buttons() & Qt.MouseButton.LeftButton):
            self._emit_navigation_at(event.position())
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if self._is_dragging and event.button() == Qt.MouseButton.LeftButton:
            self._is_dragging = False
            event.accept()
            return
        super().mouseReleaseEvent(event)
