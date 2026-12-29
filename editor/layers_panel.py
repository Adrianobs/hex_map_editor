"""Painel de camadas dinâmicas para o hex_map_editor."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QSlider,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from core.map_model import HexMap, MapLayer


class LayerRowWidget(QWidget):
    """Linha interativa de uma camada no ``LayersPanel``."""

    visibility_toggled = Signal(str, bool)
    lock_toggled = Signal(str, bool)
    opacity_changed = Signal(str, float)

    def __init__(self, layer: MapLayer, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.layer_id: str = layer.id
        self.setObjectName(f"layer_row_{layer.id}")

        layout = QHBoxLayout(self)
        layout.setContentsMargins(4, 2, 4, 2)
        layout.setSpacing(4)

        self.visibility_checkbox = QCheckBox(self)
        self.visibility_checkbox.setObjectName(f"layer_visible_{layer.id}")
        self.visibility_checkbox.setToolTip("Alternar visibilidade da camada")
        self.visibility_checkbox.setChecked(layer.visible)
        self.visibility_checkbox.toggled.connect(self._on_visibility_toggled)
        layout.addWidget(self.visibility_checkbox)

        self.lock_button = QToolButton(self)
        self.lock_button.setObjectName(f"layer_lock_{layer.id}")
        self.lock_button.setToolTip("Travar/destravar edição da camada")
        self.lock_button.setCheckable(True)
        self.lock_button.setChecked(layer.locked)
        self._update_lock_label(layer.locked)
        self.lock_button.toggled.connect(self._on_lock_toggled)
        layout.addWidget(self.lock_button)

        self.name_label = QLabel(layer.name, self)
        self.name_label.setObjectName(f"layer_name_{layer.id}")
        self.name_label.setMinimumWidth(60)
        layout.addWidget(self.name_label, 1)

        self.opacity_slider = QSlider(Qt.Orientation.Horizontal, self)
        self.opacity_slider.setObjectName(f"layer_opacity_{layer.id}")
        self.opacity_slider.setToolTip("Opacidade da camada (0%–100%)")
        self.opacity_slider.setRange(0, 100)
        self.opacity_slider.setFixedWidth(64)
        opacity_pct = round(layer.opacity * 100)
        self.opacity_slider.setValue(opacity_pct)
        self.opacity_slider.valueChanged.connect(self._on_opacity_changed)
        layout.addWidget(self.opacity_slider)

        self.opacity_label = QLabel(f"{opacity_pct}%", self)
        self.opacity_label.setObjectName(f"layer_opacity_label_{layer.id}")
        self.opacity_label.setFixedWidth(34)
        self.opacity_label.setAlignment(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        )
        layout.addWidget(self.opacity_label)

    def _update_lock_label(self, locked: bool) -> None:
        self.lock_button.setText("L" if locked else "U")

    def _on_visibility_toggled(self, checked: bool) -> None:
        self.visibility_toggled.emit(self.layer_id, bool(checked))

    def _on_lock_toggled(self, checked: bool) -> None:
        self._update_lock_label(bool(checked))
        self.lock_toggled.emit(self.layer_id, bool(checked))

    def _on_opacity_changed(self, value: int) -> None:
        self.opacity_label.setText(f"{value}%")
        self.opacity_changed.emit(self.layer_id, value / 100.0)


class LayersPanel(QWidget):
    """Painel lateral para gerenciar as N camadas dinâmicas do mapa ativo."""

    active_layer_changed = Signal(str)
    layers_changed = Signal()
    layer_visibility_changed = Signal(str, bool)
    layer_lock_changed = Signal(str, bool)
    layer_opacity_changed = Signal(str, float)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("layers_panel")

        self._map_data: HexMap | None = None
        self._active_layer_id: str | None = None
        self._row_widgets: dict[str, LayerRowWidget] = {}
        self._syncing: bool = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(2, 2, 2, 2)
        layout.setSpacing(4)

        actions_row = QHBoxLayout()
        actions_row.setContentsMargins(0, 0, 0, 0)
        actions_row.setSpacing(2)

        self.add_layer_button = QToolButton(self)
        self.add_layer_button.setObjectName("add_layer_button")
        self.add_layer_button.setText("+")
        self.add_layer_button.setToolTip("Adicionar camada")
        self.add_layer_button.clicked.connect(lambda: self.add_layer())
        actions_row.addWidget(self.add_layer_button)

        self.remove_layer_button = QToolButton(self)
        self.remove_layer_button.setObjectName("remove_layer_button")
        self.remove_layer_button.setText("-")
        self.remove_layer_button.setToolTip("Remover camada selecionada")
        self.remove_layer_button.clicked.connect(self.remove_active_layer)
        actions_row.addWidget(self.remove_layer_button)

        self.rename_layer_button = QToolButton(self)
        self.rename_layer_button.setObjectName("rename_layer_button")
        self.rename_layer_button.setText("Ren.")
        self.rename_layer_button.setToolTip("Renomear camada selecionada")
        self.rename_layer_button.clicked.connect(self._on_rename_clicked)
        actions_row.addWidget(self.rename_layer_button)

        self.move_up_button = QToolButton(self)
        self.move_up_button.setObjectName("move_layer_up_button")
        self.move_up_button.setText("↑")
        self.move_up_button.setToolTip("Mover camada para cima (maior z-index)")
        self.move_up_button.clicked.connect(self.move_active_layer_up)
        actions_row.addWidget(self.move_up_button)

        self.move_down_button = QToolButton(self)
        self.move_down_button.setObjectName("move_layer_down_button")
        self.move_down_button.setText("↓")
        self.move_down_button.setToolTip("Mover camada para baixo (menor z-index)")
        self.move_down_button.clicked.connect(self.move_active_layer_down)
        actions_row.addWidget(self.move_down_button)

        actions_row.addStretch(1)
        layout.addLayout(actions_row)

        self.layers_list = QListWidget(self)
        self.layers_list.setObjectName("layers_list")
        self.layers_list.currentItemChanged.connect(self._on_current_item_changed)
        layout.addWidget(self.layers_list, 1)

        self._update_action_states()

    @property
    def map_data(self) -> HexMap | None:
        return self._map_data

    @property
    def active_layer_id(self) -> str | None:
        return self._active_layer_id

    def layer_count(self) -> int:
        return self.layers_list.count()

    def layer_ids_in_display_order(self) -> list[str]:
        ids: list[str] = []
        for row in range(self.layers_list.count()):
            item = self.layers_list.item(row)
            if item is not None:
                layer_id = item.data(Qt.ItemDataRole.UserRole)
                if isinstance(layer_id, str):
                    ids.append(layer_id)
        return ids

    def row_widget_for_layer(self, layer_id: str) -> LayerRowWidget | None:
        return self._row_widgets.get(layer_id)

    def set_map(
        self,
        map_data: HexMap | None,
        active_layer_id: str | None = None,
    ) -> None:
        """Define o mapa ativo exibido pelo painel de camadas."""
        self._map_data = map_data
        if map_data is None or not map_data.layers:
            self._active_layer_id = None
        elif active_layer_id is not None and map_data.get_layer(active_layer_id) is not None:
            self._active_layer_id = active_layer_id
        elif (
            self._active_layer_id is not None
            and map_data.get_layer(self._active_layer_id) is not None
        ):
            pass
        else:
            self._active_layer_id = map_data.layers[0].id
        self.refresh()

    def set_active_layer(self, layer_id: str) -> None:
        """Seleciona visualmente a camada ``layer_id`` na lista."""
        if self._map_data is None or self._map_data.get_layer(layer_id) is None:
            return
        self._active_layer_id = layer_id
        self._syncing = True
        try:
            for row in range(self.layers_list.count()):
                item = self.layers_list.item(row)
                if item is not None and item.data(Qt.ItemDataRole.UserRole) == layer_id:
                    self.layers_list.setCurrentRow(row)
                    break
        finally:
            self._syncing = False
        self._update_action_states()

    def refresh(self) -> None:
        """Reconstrói a lista de camadas em ordem de renderização (topo para base)."""
        self._syncing = True
        try:
            self.layers_list.clear()
            self._row_widgets.clear()
            if self._map_data is None:
                return

            ordered = sorted(
                self._map_data.layers,
                key=lambda layer: layer.z_index,
                reverse=True,
            )
            selected_row = -1
            for row, layer in enumerate(ordered):
                item = QListWidgetItem(self.layers_list)
                item.setData(Qt.ItemDataRole.UserRole, layer.id)
                row_widget = LayerRowWidget(layer, self.layers_list)
                row_widget.visibility_toggled.connect(self._on_layer_visibility_toggled)
                row_widget.lock_toggled.connect(self._on_layer_lock_toggled)
                row_widget.opacity_changed.connect(self._on_layer_opacity_changed)
                item.setSizeHint(row_widget.sizeHint())
                self.layers_list.addItem(item)
                self.layers_list.setItemWidget(item, row_widget)
                self._row_widgets[layer.id] = row_widget
                if layer.id == self._active_layer_id:
                    selected_row = row

            if selected_row >= 0:
                self.layers_list.setCurrentRow(selected_row)
            elif self.layers_list.count() > 0:
                self.layers_list.setCurrentRow(0)
                first_item = self.layers_list.item(0)
                if first_item is not None:
                    self._active_layer_id = first_item.data(Qt.ItemDataRole.UserRole)
        finally:
            self._syncing = False
        self._update_action_states()

    def _generate_layer_id(self) -> tuple[str, str]:
        assert self._map_data is not None
        existing = {layer.id for layer in self._map_data.layers}
        counter = len(existing) + 1
        while True:
            candidate_id = f"layer_{counter}"
            if candidate_id not in existing:
                return candidate_id, f"Camada {counter}"
            counter += 1

    def add_layer(self, name: str | None = None) -> MapLayer | None:
        """Adiciona uma nova camada ao mapa ativo usando ``HexMap.add_layer``."""
        if self._map_data is None:
            return None
        layer_id, default_name = self._generate_layer_id()
        resolved_name = name.strip() if isinstance(name, str) and name.strip() else default_name
        layer = self._map_data.add_layer(layer_id, resolved_name)
        self._active_layer_id = layer.id
        self.refresh()
        self.layers_changed.emit()
        self.active_layer_changed.emit(layer.id)
        return layer

    def remove_active_layer(self) -> MapLayer | None:
        """Remove a camada ativa, impedindo deixar o mapa sem camadas."""
        if self._map_data is None or len(self._map_data.layers) <= 1:
            return None
        if self._active_layer_id is None:
            return None
        removed = self._map_data.remove_layer(self._active_layer_id)
        self._active_layer_id = self._map_data.layers[0].id
        self.refresh()
        self.layers_changed.emit()
        self.active_layer_changed.emit(self._active_layer_id)
        return removed

    def rename_layer(self, layer_id: str, new_name: str) -> MapLayer | None:
        """Renomeia uma camada existente usando ``HexMap.rename_layer``."""
        if self._map_data is None:
            return None
        cleaned = new_name.strip()
        if not cleaned:
            return None
        layer = self._map_data.rename_layer(layer_id, cleaned)
        self.refresh()
        self.layers_changed.emit()
        return layer

    def move_active_layer_up(self) -> bool:
        """Move a camada ativa para cima na pilha visual (maior ``z_index``)."""
        if self._map_data is None or self._active_layer_id is None:
            return False
        current_idx = next(
            (
                idx
                for idx, layer in enumerate(self._map_data.layers)
                if layer.id == self._active_layer_id
            ),
            None,
        )
        if current_idx is None or current_idx >= len(self._map_data.layers) - 1:
            return False
        self._map_data.move_layer(self._active_layer_id, current_idx + 1)
        self.refresh()
        self.layers_changed.emit()
        return True

    def move_active_layer_down(self) -> bool:
        """Move a camada ativa para baixo na pilha visual (menor ``z_index``)."""
        if self._map_data is None or self._active_layer_id is None:
            return False
        current_idx = next(
            (
                idx
                for idx, layer in enumerate(self._map_data.layers)
                if layer.id == self._active_layer_id
            ),
            None,
        )
        if current_idx is None or current_idx <= 0:
            return False
        self._map_data.move_layer(self._active_layer_id, current_idx - 1)
        self.refresh()
        self.layers_changed.emit()
        return True

    def _on_rename_clicked(self) -> None:
        if self._map_data is None or self._active_layer_id is None:
            return
        layer = self._map_data.get_layer(self._active_layer_id)
        if layer is None:
            return
        new_name, ok = QInputDialog.getText(
            self,
            "Renomear Camada",
            "Novo nome da camada:",
            text=layer.name,
        )
        if ok and new_name.strip():
            self.rename_layer(layer.id, new_name)

    def _on_current_item_changed(
        self,
        current: QListWidgetItem | None,
        previous: QListWidgetItem | None,
    ) -> None:
        del previous
        if self._syncing or current is None:
            return
        layer_id = current.data(Qt.ItemDataRole.UserRole)
        if isinstance(layer_id, str) and layer_id != self._active_layer_id:
            self._active_layer_id = layer_id
            self._update_action_states()
            self.active_layer_changed.emit(layer_id)

    def _on_layer_visibility_toggled(self, layer_id: str, visible: bool) -> None:
        if self._map_data is None:
            return
        layer = self._map_data.get_layer(layer_id)
        if layer is None:
            return
        layer.visible = visible
        self.layer_visibility_changed.emit(layer_id, visible)
        self.layers_changed.emit()

    def _on_layer_lock_toggled(self, layer_id: str, locked: bool) -> None:
        if self._map_data is None:
            return
        layer = self._map_data.get_layer(layer_id)
        if layer is None:
            return
        layer.locked = locked
        self.layer_lock_changed.emit(layer_id, locked)
        self.layers_changed.emit()

    def _on_layer_opacity_changed(self, layer_id: str, opacity: float) -> None:
        if self._map_data is None:
            return
        layer = self._map_data.get_layer(layer_id)
        if layer is None:
            return
        layer.opacity = max(0.0, min(1.0, float(opacity)))
        self.layer_opacity_changed.emit(layer_id, layer.opacity)
        self.layers_changed.emit()

    def _update_action_states(self) -> None:
        has_map = self._map_data is not None
        layers = self._map_data.layers if self._map_data is not None else []
        self.add_layer_button.setEnabled(has_map)
        self.remove_layer_button.setEnabled(len(layers) > 1 and self._active_layer_id is not None)
        self.rename_layer_button.setEnabled(has_map and self._active_layer_id is not None)

        current_idx = next(
            (idx for idx, layer in enumerate(layers) if layer.id == self._active_layer_id),
            None,
        )
        self.move_up_button.setEnabled(
            current_idx is not None and current_idx < len(layers) - 1
        )
        self.move_down_button.setEnabled(current_idx is not None and current_idx > 0)
