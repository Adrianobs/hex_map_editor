"""Diálogo de geração procedural de tiles e autotiles multi-tema."""

from __future__ import annotations

from pathlib import Path

from PIL import Image
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QImage, QPainter, QPixmap
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from core.asset_catalog import DEFAULT_TILE_HEIGHT, DEFAULT_TILE_WIDTH
from core.asset_generator import (
    AUTOTILE_GRID_COLS,
    AUTOTILE_GRID_ROWS,
    DEFAULT_SEED,
    AssetGenKind,
    EnvironmentKind,
    GeneratedAsset,
    GenerationConfig,
    generate_and_save_asset,
    generate_asset_image,
    list_theme_presets,
)


def _pil_rgba_to_qpixmap_with_checkerboard(
    image: Image.Image,
    *,
    cell_size: int = 8,
) -> QPixmap:
    """Converte uma ``PIL.Image.Image`` RGBA em ``QPixmap`` sobre fundo xadrez."""
    rgba = image if image.mode == "RGBA" else image.convert("RGBA")
    width, height = rgba.size
    raw = rgba.tobytes("raw", "RGBA")
    qimage = QImage(raw, width, height, width * 4, QImage.Format.Format_RGBA8888).copy()

    canvas = QPixmap(width, height)
    canvas.fill(Qt.GlobalColor.transparent)
    painter = QPainter(canvas)
    try:
        light = QColor(210, 214, 220)
        dark = QColor(168, 174, 182)
        for y in range(0, height, cell_size):
            for x in range(0, width, cell_size):
                is_light = ((x // cell_size) + (y // cell_size)) % 2 == 0
                painter.fillRect(x, y, cell_size, cell_size, light if is_light else dark)
        painter.drawImage(0, 0, qimage)
    finally:
        painter.end()
    return canvas


class AssetGeneratorDialog(QDialog):
    """Diálogo para gerar e salvar tiles fixos e autotiles PNG RGBA."""

    asset_generated = Signal(str, str)

    def __init__(
        self,
        assets_root: Path | str,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("asset_generator_dialog")
        self.setWindowTitle("Gerador de Assets (Tiles e Autotiles)")
        self.resize(560, 620)

        self._assets_root: Path = Path(assets_root)
        self._last_generated_asset: GeneratedAsset | None = None
        self._last_tile_cols: int = 4
        self._last_tile_rows: int = 4

        main_layout = QVBoxLayout(self)
        form_layout = QFormLayout()

        self.kind_combo = QComboBox(self)
        self.kind_combo.setObjectName("generator_kind_combo")
        self.kind_combo.addItem("Autotile 6 vizinhos", "autotile")
        self.kind_combo.addItem("Tile fixo / Spritesheet vertical", "tile")
        self.kind_combo.currentIndexChanged.connect(self._on_kind_changed)
        form_layout.addRow("Tipo:", self.kind_combo)

        self.theme_combo = QComboBox(self)
        self.theme_combo.setObjectName("generator_theme_combo")
        for preset in list_theme_presets():
            self.theme_combo.addItem(preset.label, preset.id)
        form_layout.addRow("Tema:", self.theme_combo)

        self.environment_combo = QComboBox(self)
        self.environment_combo.setObjectName("generator_environment_combo")
        self.environment_combo.addItem("Externo", "externo")
        self.environment_combo.addItem("Interno", "interno")
        form_layout.addRow("Ambiente:", self.environment_combo)

        self.filename_edit = QLineEdit(self)
        self.filename_edit.setObjectName("generator_filename_edit")
        self.filename_edit.setPlaceholderText("ex.: terreno_medieval.png")
        self.filename_edit.setText("asset_gerado.png")
        form_layout.addRow("Nome do arquivo:", self.filename_edit)

        size_row = QHBoxLayout()
        self.tile_width_spin = QSpinBox(self)
        self.tile_width_spin.setObjectName("generator_tile_width_spin")
        self.tile_width_spin.setRange(8, 256)
        self.tile_width_spin.setValue(DEFAULT_TILE_WIDTH)
        size_row.addWidget(QLabel("Largura:", self))
        size_row.addWidget(self.tile_width_spin)

        self.tile_height_spin = QSpinBox(self)
        self.tile_height_spin.setObjectName("generator_tile_height_spin")
        self.tile_height_spin.setRange(8, 256)
        self.tile_height_spin.setValue(DEFAULT_TILE_HEIGHT)
        size_row.addWidget(QLabel("Altura:", self))
        size_row.addWidget(self.tile_height_spin)
        form_layout.addRow("Tamanho do tile:", size_row)

        grid_row = QHBoxLayout()
        self.cols_spin = QSpinBox(self)
        self.cols_spin.setObjectName("generator_cols_spin")
        self.cols_spin.setRange(1, 32)
        self.cols_spin.setValue(AUTOTILE_GRID_COLS)
        grid_row.addWidget(QLabel("Colunas:", self))
        grid_row.addWidget(self.cols_spin)

        self.rows_spin = QSpinBox(self)
        self.rows_spin.setObjectName("generator_rows_spin")
        self.rows_spin.setRange(1, 64)
        self.rows_spin.setValue(AUTOTILE_GRID_ROWS)
        grid_row.addWidget(QLabel("Linhas:", self))
        grid_row.addWidget(self.rows_spin)
        form_layout.addRow("Grade (cols × linhas):", grid_row)

        self.seed_spin = QSpinBox(self)
        self.seed_spin.setObjectName("generator_seed_spin")
        self.seed_spin.setRange(0, 999_999)
        self.seed_spin.setValue(DEFAULT_SEED)
        form_layout.addRow("Seed:", self.seed_spin)

        main_layout.addLayout(form_layout)

        preview_title = QLabel("Pré-visualização (RGBA com fundo quadriculado):", self)
        main_layout.addWidget(preview_title)

        self.preview_scroll = QScrollArea(self)
        self.preview_scroll.setObjectName("generator_preview_scroll")
        self.preview_scroll.setWidgetResizable(True)
        self.preview_scroll.setMinimumHeight(240)

        self.preview_label = QLabel("Clique em 'Pré-visualizar' para gerar a imagem.", self)
        self.preview_label.setObjectName("generator_preview_label")
        self.preview_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview_scroll.setWidget(self.preview_label)
        main_layout.addWidget(self.preview_scroll, 1)

        self.status_label = QLabel("", self)
        self.status_label.setObjectName("generator_status_label")
        self.status_label.setWordWrap(True)
        main_layout.addWidget(self.status_label)

        buttons_row = QHBoxLayout()
        self.preview_button = QPushButton("Pré-visualizar", self)
        self.preview_button.setObjectName("generator_preview_button")
        self.preview_button.clicked.connect(self.update_preview)
        buttons_row.addWidget(self.preview_button)

        self.generate_button = QPushButton("Gerar e Salvar", self)
        self.generate_button.setObjectName("generator_generate_button")
        self.generate_button.setDefault(True)
        self.generate_button.clicked.connect(self.generate_and_save)
        buttons_row.addWidget(self.generate_button)

        buttons_row.addStretch(1)

        self.close_button = QPushButton("Fechar", self)
        self.close_button.setObjectName("generator_close_button")
        self.close_button.clicked.connect(self.close)
        buttons_row.addWidget(self.close_button)
        main_layout.addLayout(buttons_row)

        self._on_kind_changed()

    @property
    def assets_root(self) -> Path:
        return self._assets_root

    @property
    def last_generated_asset(self) -> GeneratedAsset | None:
        return self._last_generated_asset

    def set_assets_root(self, root: Path | str) -> None:
        """Atualiza o diretório raiz de assets usado ao salvar."""
        self._assets_root = Path(root)

    def current_config(self) -> GenerationConfig:
        """Constrói ``GenerationConfig`` a partir dos controles atuais."""
        kind_value = str(self.kind_combo.currentData())
        kind: AssetGenKind = "autotile" if kind_value == "autotile" else "tile"
        env_value = str(self.environment_combo.currentData())
        environment: EnvironmentKind = "interno" if env_value == "interno" else "externo"
        theme = str(self.theme_combo.currentData())
        return GenerationConfig(
            kind=kind,
            environment=environment,
            theme=theme,
            filename=self.filename_edit.text(),
            tile_width=int(self.tile_width_spin.value()),
            tile_height=int(self.tile_height_spin.value()),
            cols=int(self.cols_spin.value()),
            rows=int(self.rows_spin.value()),
            seed=int(self.seed_spin.value()),
        )

    def update_preview(self) -> QPixmap:
        """Gera a imagem em memória e atualiza o preview sem gravar em disco."""
        config = self.current_config()
        image = generate_asset_image(config)
        pixmap = _pil_rgba_to_qpixmap_with_checkerboard(image)
        self.preview_label.setPixmap(pixmap)
        self.preview_label.setText("")
        self.status_label.setText(
            f"Pré-visualização pronta: {image.width}×{image.height} px "
            f"({config.kind}, {config.theme}, {config.environment}, seed={config.seed})."
        )
        return pixmap

    def generate_and_save(self) -> GeneratedAsset | None:
        """Gera a imagem, grava no diretório correto e emite ``asset_generated``."""
        config = self.current_config()
        try:
            generated = generate_and_save_asset(
                config,
                self._assets_root,
                allow_overwrite=False,
            )
        except (ValueError, FileExistsError, OSError) as exc:
            self.status_label.setText(f"Erro ao gerar asset: {exc}")
            return None

        self._last_generated_asset = generated
        image = generate_asset_image(config)
        self.preview_label.setPixmap(_pil_rgba_to_qpixmap_with_checkerboard(image))
        self.preview_label.setText("")
        self.status_label.setText(f"Asset salvo em: {generated.path}")
        self.asset_generated.emit(generated.kind, str(generated.path))
        return generated

    def _on_kind_changed(self) -> None:
        is_autotile = str(self.kind_combo.currentData()) == "autotile"
        if is_autotile:
            if self.cols_spin.isEnabled():
                self._last_tile_cols = int(self.cols_spin.value())
                self._last_tile_rows = int(self.rows_spin.value())
            self.cols_spin.setValue(AUTOTILE_GRID_COLS)
            self.rows_spin.setValue(AUTOTILE_GRID_ROWS)
            self.cols_spin.setEnabled(False)
            self.rows_spin.setEnabled(False)
        else:
            self.cols_spin.setEnabled(True)
            self.rows_spin.setEnabled(True)
            self.cols_spin.setValue(self._last_tile_cols)
            self.rows_spin.setValue(self._last_tile_rows)
