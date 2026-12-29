"""Diálogo de exportação de mapas em JSON (validado) e PNG (mapa completo)."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

import jsonschema
from PySide6.QtCore import Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QCheckBox,
    QColorDialog,
    QComboBox,
    QDialog,
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from core.asset_catalog import AssetCatalog
from core.map_model import HexMap, save_map
from editor.canvas import export_map_to_png, render_map_to_image

ExportFormat = Literal["json", "png"]

__all__ = ["ExportDialog", "ExportFormat", "export_map_to_png", "render_map_to_image"]


class ExportDialog(QDialog):
    """Diálogo para exportar o mapa ativo em JSON validado ou PNG completo."""

    export_completed = Signal(str, str)
    export_failed = Signal(str)

    def __init__(
        self,
        map_data: HexMap,
        catalog: AssetCatalog | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("export_dialog")
        self.setWindowTitle("Exportar Mapa")
        self.setMinimumWidth(420)

        self._map_data = map_data
        self._catalog = catalog
        self._bg_color = QColor(30, 32, 38, 255)
        self._last_exported_path: Path | None = None

        root_layout = QVBoxLayout(self)
        form_layout = QFormLayout()

        self.format_combo = QComboBox(self)
        self.format_combo.setObjectName("export_format_combo")
        self.format_combo.addItem("JSON (Mapa validado)", "json")
        self.format_combo.addItem("PNG (Imagem completa)", "png")
        self.format_combo.currentIndexChanged.connect(self._on_format_changed)
        form_layout.addRow("Formato:", self.format_combo)

        path_row = QHBoxLayout()
        self.path_edit = QLineEdit(self)
        self.path_edit.setObjectName("export_path_edit")
        self.path_edit.setPlaceholderText("Selecione o arquivo de destino...")
        self.path_edit.textChanged.connect(self._sync_controls)
        path_row.addWidget(self.path_edit, 1)

        self.browse_button = QPushButton("Procurar...", self)
        self.browse_button.setObjectName("export_browse_button")
        self.browse_button.clicked.connect(self._on_browse_clicked)
        path_row.addWidget(self.browse_button)
        form_layout.addRow("Destino:", path_row)

        root_layout.addLayout(form_layout)

        self.png_options_group = QGroupBox("Opções de PNG", self)
        self.png_options_group.setObjectName("export_png_options_group")
        png_layout = QVBoxLayout(self.png_options_group)

        self.transparent_bg_checkbox = QCheckBox("Fundo transparente (RGBA)", self)
        self.transparent_bg_checkbox.setObjectName("export_transparent_bg_checkbox")
        self.transparent_bg_checkbox.setChecked(True)
        self.transparent_bg_checkbox.toggled.connect(self._sync_controls)
        png_layout.addWidget(self.transparent_bg_checkbox)

        bg_color_row = QHBoxLayout()
        bg_color_label = QLabel("Cor do fundo sólido:", self)
        bg_color_row.addWidget(bg_color_label)

        self.bg_color_button = QPushButton("Selecionar cor...", self)
        self.bg_color_button.setObjectName("export_bg_color_button")
        self.bg_color_button.clicked.connect(self._on_pick_color_clicked)
        bg_color_row.addWidget(self.bg_color_button)
        bg_color_row.addStretch(1)
        png_layout.addLayout(bg_color_row)

        self.include_grid_checkbox = QCheckBox("Incluir grade hexagonal", self)
        self.include_grid_checkbox.setObjectName("export_include_grid_checkbox")
        self.include_grid_checkbox.setChecked(False)
        png_layout.addWidget(self.include_grid_checkbox)

        root_layout.addWidget(self.png_options_group)

        self.status_label = QLabel("", self)
        self.status_label.setObjectName("export_status_label")
        self.status_label.setWordWrap(True)
        root_layout.addWidget(self.status_label)

        buttons_row = QHBoxLayout()
        buttons_row.addStretch(1)

        self.export_button = QPushButton("Exportar", self)
        self.export_button.setObjectName("export_confirm_button")
        self.export_button.setDefault(True)
        self.export_button.clicked.connect(self._on_export_clicked)
        buttons_row.addWidget(self.export_button)

        self.cancel_button = QPushButton("Cancelar", self)
        self.cancel_button.setObjectName("export_cancel_button")
        self.cancel_button.clicked.connect(self.reject)
        buttons_row.addWidget(self.cancel_button)

        root_layout.addLayout(buttons_row)

        self._update_color_button_style()
        self._sync_controls()

    @property
    def last_exported_path(self) -> Path | None:
        return self._last_exported_path

    def set_context(
        self,
        map_data: HexMap,
        catalog: AssetCatalog | None = None,
    ) -> None:
        """Atualiza o mapa e o catálogo alvo antes de reexibir o diálogo."""
        self._map_data = map_data
        self._catalog = catalog
        self.status_label.setText("")

    def selected_format(self) -> ExportFormat:
        """Retorna o formato atualmente selecionado (``'json'`` ou ``'png'``)."""
        data = self.format_combo.currentData()
        return "png" if data == "png" else "json"

    def set_format(self, fmt: ExportFormat) -> None:
        """Seleciona o formato desejado na combo box."""
        idx = self.format_combo.findData(fmt)
        if idx >= 0:
            self.format_combo.setCurrentIndex(idx)

    def output_path(self) -> Path | None:
        """Retorna o caminho preenchido no campo de destino, ou ``None`` se vazio."""
        raw = self.path_edit.text().strip()
        return Path(raw) if raw else None

    def set_output_path(self, path: str | Path) -> None:
        """Define o caminho de destino no campo de texto."""
        self.path_edit.setText(str(path))

    def background_color(self) -> QColor:
        """Retorna a cor de fundo sólido configurada."""
        return QColor(self._bg_color)

    def set_background_color(self, color: QColor) -> None:
        """Define a cor de fundo sólido (sempre opaca, ``alpha == 255``)."""
        if not color.isValid():
            return
        solid = QColor(color)
        solid.setAlpha(255)
        self._bg_color = solid
        self._update_color_button_style()

    def _update_color_button_style(self) -> None:
        hex_name = self._bg_color.name()
        luminance = (
            0.299 * self._bg_color.red()
            + 0.587 * self._bg_color.green()
            + 0.114 * self._bg_color.blue()
        )
        fg = "#000000" if luminance > 140 else "#ffffff"
        self.bg_color_button.setText(hex_name.upper())
        self.bg_color_button.setStyleSheet(
            f"background-color: {hex_name}; color: {fg}; padding: 4px 10px;"
        )

    def _on_format_changed(self, _index: int) -> None:
        current = self.path_edit.text().strip()
        if current:
            path = Path(current)
            target_ext = ".png" if self.selected_format() == "png" else ".json"
            if path.suffix.lower() in (".json", ".png") and path.suffix.lower() != target_ext:
                self.path_edit.setText(str(path.with_suffix(target_ext)))
        self._sync_controls()

    def _sync_controls(self, *_args: object) -> None:
        is_png = self.selected_format() == "png"
        self.png_options_group.setEnabled(is_png)
        self.bg_color_button.setEnabled(
            is_png and not self.transparent_bg_checkbox.isChecked()
        )
        has_path = bool(self.path_edit.text().strip())
        self.export_button.setEnabled(has_path)

    def _on_browse_clicked(self) -> None:
        fmt = self.selected_format()
        if fmt == "png":
            file_filter = "Imagem PNG (*.png)"
            default_ext = ".png"
        else:
            file_filter = "Mapa JSON (*.json)"
            default_ext = ".json"

        suggested = self.path_edit.text().strip()
        if not suggested:
            safe_name = self._map_data.name.strip().replace(" ", "_") or "mapa"
            suggested = f"{safe_name}{default_ext}"

        chosen, _ = QFileDialog.getSaveFileName(
            self,
            "Selecionar arquivo de exportação",
            suggested,
            file_filter,
        )
        if chosen:
            path = Path(chosen)
            if path.suffix.lower() != default_ext:
                path = path.with_suffix(default_ext)
            self.path_edit.setText(str(path))

    def _on_pick_color_clicked(self) -> None:
        color = QColorDialog.getColor(
            self._bg_color,
            self,
            "Selecionar cor de fundo",
        )
        if color.isValid():
            self.set_background_color(color)

    def _on_export_clicked(self) -> None:
        target = self.output_path()
        if target is None:
            msg = "Informe um caminho de destino válido."
            self.status_label.setText(msg)
            self.export_failed.emit(msg)
            return

        fmt = self.selected_format()
        try:
            if fmt == "json":
                saved_path = save_map(self._map_data, target)
            else:
                saved_path = export_map_to_png(
                    self._map_data,
                    target,
                    catalog=self._catalog,
                    transparent_background=self.transparent_bg_checkbox.isChecked(),
                    background_color=self._bg_color,
                    include_grid=self.include_grid_checkbox.isChecked(),
                )
        except (jsonschema.ValidationError, OSError, ValueError) as exc:
            msg = f"Erro ao exportar ({fmt.upper()}): {exc}"
            self.status_label.setText(msg)
            self.export_failed.emit(msg)
            return

        self._last_exported_path = saved_path
        self.status_label.setText(f"Exportado com sucesso em {saved_path}")
        self.export_completed.emit(fmt, str(saved_path))
        self.accept()
