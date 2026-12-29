"""Inspetor compacto e contextual de transformação (scale e offset) por elemento."""

from __future__ import annotations

from PySide6.QtCore import QSignalBlocker, Qt, Signal
from PySide6.QtWidgets import (
    QDoubleSpinBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from core.map_model import PlacedTile

UI_MIN_SCALE: float = 0.5
UI_MAX_SCALE: float = 3.0
UI_SCALE_STEP: float = 0.05
UI_SLIDER_FACTOR: int = 100
UI_OFFSET_LIMIT: float = 512.0


class ElementTransformInspector(QWidget):
    """Painel compacto para inspecionar e ajustar ``scale``, ``offset_x`` e ``offset_y``."""

    transform_interaction_started = Signal()
    transform_preview_requested = Signal(float, float, float)
    transform_commit_requested = Signal(float, float, float)
    reset_requested = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("element_transform_inspector")

        self._has_selection: bool = False
        self._locked: bool = False
        self._slider_dragging: bool = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(6, 6, 6, 6)
        layout.setSpacing(6)

        self.title_label = QLabel("Transformação do Elemento", self)
        self.title_label.setObjectName("transform_title_label")
        layout.addWidget(self.title_label)

        self.selection_info_label = QLabel("Nenhum elemento selecionado", self)
        self.selection_info_label.setObjectName("transform_selection_info_label")
        self.selection_info_label.setWordWrap(True)
        layout.addWidget(self.selection_info_label)

        self.locked_notice_label = QLabel("Camada bloqueada (somente leitura)", self)
        self.locked_notice_label.setObjectName("transform_locked_notice_label")
        self.locked_notice_label.setVisible(False)
        layout.addWidget(self.locked_notice_label)

        form_layout = QFormLayout()
        form_layout.setContentsMargins(0, 0, 0, 0)
        form_layout.setSpacing(4)

        scale_row = QHBoxLayout()
        scale_row.setContentsMargins(0, 0, 0, 0)
        scale_row.setSpacing(6)

        self.scale_slider = QSlider(Qt.Orientation.Horizontal, self)
        self.scale_slider.setObjectName("transform_scale_slider")
        self.scale_slider.setRange(
            int(round(UI_MIN_SCALE * UI_SLIDER_FACTOR)),
            int(round(UI_MAX_SCALE * UI_SLIDER_FACTOR)),
        )
        self.scale_slider.setSingleStep(int(round(UI_SCALE_STEP * UI_SLIDER_FACTOR)))
        self.scale_slider.setPageStep(10)
        self.scale_slider.setValue(int(round(1.0 * UI_SLIDER_FACTOR)))

        self.scale_spin = QDoubleSpinBox(self)
        self.scale_spin.setObjectName("transform_scale_spin")
        self.scale_spin.setRange(UI_MIN_SCALE, UI_MAX_SCALE)
        self.scale_spin.setSingleStep(UI_SCALE_STEP)
        self.scale_spin.setDecimals(2)
        self.scale_spin.setValue(1.0)

        scale_row.addWidget(self.scale_slider, 1)
        scale_row.addWidget(self.scale_spin)
        form_layout.addRow("Escala:", scale_row)

        self.offset_x_spin = QDoubleSpinBox(self)
        self.offset_x_spin.setObjectName("transform_offset_x_spin")
        self.offset_x_spin.setRange(-UI_OFFSET_LIMIT, UI_OFFSET_LIMIT)
        self.offset_x_spin.setSingleStep(1.0)
        self.offset_x_spin.setDecimals(1)
        self.offset_x_spin.setValue(0.0)
        form_layout.addRow("Offset X:", self.offset_x_spin)

        self.offset_y_spin = QDoubleSpinBox(self)
        self.offset_y_spin.setObjectName("transform_offset_y_spin")
        self.offset_y_spin.setRange(-UI_OFFSET_LIMIT, UI_OFFSET_LIMIT)
        self.offset_y_spin.setSingleStep(1.0)
        self.offset_y_spin.setDecimals(1)
        self.offset_y_spin.setValue(0.0)
        form_layout.addRow("Offset Y:", self.offset_y_spin)

        layout.addLayout(form_layout)

        self.reset_button = QPushButton("Resetar transformação", self)
        self.reset_button.setObjectName("transform_reset_button")
        layout.addWidget(self.reset_button)

        self.scale_slider.sliderPressed.connect(self._on_slider_pressed)
        self.scale_slider.valueChanged.connect(self._on_scale_slider_changed)
        self.scale_slider.sliderReleased.connect(self._on_slider_released)

        self.scale_spin.valueChanged.connect(self._on_scale_spin_changed)
        self.scale_spin.editingFinished.connect(self._on_spin_editing_finished)

        self.offset_x_spin.valueChanged.connect(self._on_offset_changed)
        self.offset_x_spin.editingFinished.connect(self._on_spin_editing_finished)

        self.offset_y_spin.valueChanged.connect(self._on_offset_changed)
        self.offset_y_spin.editingFinished.connect(self._on_spin_editing_finished)

        self.reset_button.clicked.connect(self.reset_requested.emit)

        self.clear_selection()

    @property
    def has_selection(self) -> bool:
        return self._has_selection

    @property
    def is_locked(self) -> bool:
        return self._locked

    def current_values(self) -> tuple[float, float, float]:
        """Retorna ``(scale, offset_x, offset_y)`` atualmente exibidos nos controles."""
        return (
            float(self.scale_spin.value()),
            float(self.offset_x_spin.value()),
            float(self.offset_y_spin.value()),
        )

    def set_selection(
        self,
        *,
        layer_name: str,
        coord: tuple[int, int],
        tile: PlacedTile,
        locked: bool,
    ) -> None:
        """Exibe o inspetor preenchido com os dados do elemento selecionado."""
        self._has_selection = True
        self._locked = bool(locked)

        asset_label = tile.asset_file or f"{tile.tileset_id}:{tile.tile_id}"
        self.selection_info_label.setText(
            f"Camada: {layer_name} | Hex: ({coord[0]}, {coord[1]}) | Asset: {asset_label}"
        )
        self.locked_notice_label.setVisible(self._locked)

        clamped_scale = max(UI_MIN_SCALE, min(UI_MAX_SCALE, float(tile.scale)))
        with (
            QSignalBlocker(self.scale_slider),
            QSignalBlocker(self.scale_spin),
            QSignalBlocker(self.offset_x_spin),
            QSignalBlocker(self.offset_y_spin),
        ):
            self.scale_slider.setValue(int(round(clamped_scale * UI_SLIDER_FACTOR)))
            self.scale_spin.setValue(clamped_scale)
            self.offset_x_spin.setValue(float(tile.offset_x))
            self.offset_y_spin.setValue(float(tile.offset_y))

        self._set_controls_enabled(not self._locked)
        self.setVisible(True)

    def clear_selection(self) -> None:
        """Limpa a seleção e oculta o inspetor contextual."""
        self._has_selection = False
        self._locked = False
        self._slider_dragging = False
        self.selection_info_label.setText("Nenhum elemento selecionado")
        self.locked_notice_label.setVisible(False)
        self._set_controls_enabled(False)
        self.setVisible(False)

    def _set_controls_enabled(self, enabled: bool) -> None:
        self.scale_slider.setEnabled(enabled)
        self.scale_spin.setEnabled(enabled)
        self.offset_x_spin.setEnabled(enabled)
        self.offset_y_spin.setEnabled(enabled)
        self.reset_button.setEnabled(enabled)

    def _on_slider_pressed(self) -> None:
        if not self._has_selection or self._locked:
            return
        self._slider_dragging = True
        self.transform_interaction_started.emit()

    def _on_scale_slider_changed(self, raw_value: int) -> None:
        if not self._has_selection or self._locked:
            return
        scale = round(raw_value / UI_SLIDER_FACTOR, 2)
        with QSignalBlocker(self.scale_spin):
            self.scale_spin.setValue(scale)
        self.transform_preview_requested.emit(
            scale,
            float(self.offset_x_spin.value()),
            float(self.offset_y_spin.value()),
        )

    def _on_slider_released(self) -> None:
        if not self._has_selection or self._locked:
            return
        self._slider_dragging = False
        self.transform_commit_requested.emit(*self.current_values())

    def _on_scale_spin_changed(self, value: float) -> None:
        if not self._has_selection or self._locked:
            return
        with QSignalBlocker(self.scale_slider):
            self.scale_slider.setValue(int(round(value * UI_SLIDER_FACTOR)))
        self.transform_preview_requested.emit(
            float(value),
            float(self.offset_x_spin.value()),
            float(self.offset_y_spin.value()),
        )

    def _on_offset_changed(self, _value: float) -> None:
        if not self._has_selection or self._locked:
            return
        self.transform_preview_requested.emit(*self.current_values())

    def _on_spin_editing_finished(self) -> None:
        if not self._has_selection or self._locked or self._slider_dragging:
            return
        self.transform_commit_requested.emit(*self.current_values())


ElementTransformPanel = ElementTransformInspector

__all__ = [
    "ElementTransformInspector",
    "ElementTransformPanel",
    "UI_MAX_SCALE",
    "UI_MIN_SCALE",
    "UI_OFFSET_LIMIT",
    "UI_SCALE_STEP",
]
