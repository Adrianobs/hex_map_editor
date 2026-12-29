"""Paleta lateral responsiva em abas (Autotiles / Tiles) com rolagem vertical."""

from __future__ import annotations

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QIcon, QImage, QPixmap
from PySide6.QtWidgets import (
    QAbstractItemView,
    QHBoxLayout,
    QLabel,
    QListView,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from core.asset_catalog import AssetCatalog, AssetEntry, TileSlice, extract_tile_rgba
from core.map_model import AssetKind

TILE_SLICE_ROLE = int(Qt.ItemDataRole.UserRole) + 1
DEFAULT_ICON_SIZE = 40
DEFAULT_GRID_SIZE = 52


class _ResponsiveAssetList(QListWidget):
    """Lista em modo ícone com quebra automática de linha e rolagem apenas vertical."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setViewMode(QListView.ViewMode.IconMode)
        self.setFlow(QListView.Flow.LeftToRight)
        self.setWrapping(True)
        self.setResizeMode(QListView.ResizeMode.Adjust)
        self.setMovement(QListView.Movement.Static)
        self.setUniformItemSizes(True)
        self.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.setIconSize(QSize(DEFAULT_ICON_SIZE, DEFAULT_ICON_SIZE))
        self.setGridSize(QSize(DEFAULT_GRID_SIZE, DEFAULT_GRID_SIZE))
        self.setSpacing(4)
        self.setStyleSheet(
            """
            QListWidget {
                background-color: #20242b;
                border: 1px solid #353b45;
                padding: 4px;
            }
            QListWidget::item {
                border: 2px solid transparent;
                border-radius: 4px;
                padding: 2px;
            }
            QListWidget::item:hover {
                border: 2px solid #5c6b7a;
                background-color: rgba(255, 255, 255, 18);
            }
            QListWidget::item:selected {
                border: 2px solid #4da3ff;
                background-color: rgba(77, 163, 255, 64);
            }
            """
        )

    def resizeEvent(self, event) -> None:  # noqa: ANN001, N802
        super().resizeEvent(event)
        self.doItemsLayout()


class AssetPaletteWidget(QWidget):
    """Widget de paleta de assets com abas ``Autotiles`` e ``Tiles``."""

    asset_selected = Signal(object)
    reload_requested = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("asset_palette_widget")
        self._catalog: AssetCatalog | None = None
        self._selected_slice: TileSlice | None = None
        self._pixmap_cache: dict[tuple[AssetKind, str, int], QPixmap] = {}
        self._syncing_selection: bool = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)

        header_layout = QHBoxLayout()
        header_layout.setContentsMargins(0, 0, 0, 0)
        self.title_label = QLabel("Paleta", self)
        self.title_label.setObjectName("palette_title_label")
        header_layout.addWidget(self.title_label)
        header_layout.addStretch(1)

        self.reload_button = QPushButton("Recarregar", self)
        self.reload_button.setObjectName("palette_reload_button")
        self.reload_button.setToolTip("Recarregar catálogo de assets")
        self.reload_button.clicked.connect(self.reload_requested.emit)
        header_layout.addWidget(self.reload_button)
        layout.addLayout(header_layout)

        self.tab_widget = QTabWidget(self)
        self.tab_widget.setObjectName("palette_tab_widget")

        self.autotiles_list = _ResponsiveAssetList(self.tab_widget)
        self.autotiles_list.setObjectName("autotiles_palette_list")
        self.tiles_list = _ResponsiveAssetList(self.tab_widget)
        self.tiles_list.setObjectName("tiles_palette_list")

        self.tab_widget.addTab(self.autotiles_list, "Autotiles")
        self.tab_widget.addTab(self.tiles_list, "Tiles")
        layout.addWidget(self.tab_widget, 1)

        self.autotiles_list.itemClicked.connect(self._on_autotile_item_clicked)
        self.tiles_list.itemClicked.connect(self._on_tile_item_clicked)

    @property
    def catalog(self) -> AssetCatalog | None:
        return self._catalog

    def selected_slice(self) -> TileSlice | None:
        """Retorna o ``TileSlice`` atualmente selecionado, se houver."""
        return self._selected_slice

    def list_for_kind(self, asset_kind: AssetKind) -> QListWidget:
        """Retorna o ``QListWidget`` correspondente ao tipo de asset."""
        return self.autotiles_list if asset_kind == "autotile" else self.tiles_list

    def set_catalog(self, catalog: AssetCatalog) -> None:
        """Define o catálogo global e repopula ambas as abas preservando ordem alfabética."""
        self._catalog = catalog
        self._pixmap_cache.clear()
        self.refresh()

    def refresh(self) -> None:
        """Reconstrui os itens visuais das abas a partir do catálogo atual."""
        previous = self._selected_slice
        self._syncing_selection = True
        try:
            self.autotiles_list.clear()
            self.tiles_list.clear()

            if self._catalog is not None:
                self._populate_list(self.autotiles_list, self._catalog.autotiles)
                self._populate_list(self.tiles_list, self._catalog.tiles)
        finally:
            self._syncing_selection = False

        if previous is not None:
            restored = self.select_asset(
                previous.asset_kind,
                previous.asset_file,
                previous.tile_index,
                emit_signal=False,
            )
            if not restored:
                self._selected_slice = None

    def clear_selection(self) -> None:
        """Limpa a seleção visual em ambas as abas."""
        self._syncing_selection = True
        try:
            self.autotiles_list.clearSelection()
            self.autotiles_list.setCurrentItem(None)
            self.tiles_list.clearSelection()
            self.tiles_list.setCurrentItem(None)
            self._selected_slice = None
        finally:
            self._syncing_selection = False

    def select_asset(
        self,
        asset_kind: AssetKind,
        asset_file: str,
        tile_index: int = 0,
        *,
        emit_signal: bool = False,
    ) -> bool:
        """Seleciona o asset correspondente na aba correta.

        Retorna ``True`` se o item foi encontrado no catálogo atual.
        """
        target_list = self.list_for_kind(asset_kind)
        other_list = (
            self.tiles_list if asset_kind == "autotile" else self.autotiles_list
        )
        target_tab_index = 0 if asset_kind == "autotile" else 1

        matched_item: QListWidgetItem | None = None
        matched_slice: TileSlice | None = None
        for row in range(target_list.count()):
            item = target_list.item(row)
            tile_slice = item.data(TILE_SLICE_ROLE)
            if (
                isinstance(tile_slice, TileSlice)
                and tile_slice.asset_kind == asset_kind
                and tile_slice.asset_file == asset_file
                and tile_slice.tile_index == tile_index
            ):
                matched_item = item
                matched_slice = tile_slice
                break

        if matched_item is None or matched_slice is None:
            return False

        self._syncing_selection = True
        try:
            other_list.clearSelection()
            other_list.setCurrentItem(None)
            self.tab_widget.setCurrentIndex(target_tab_index)
            target_list.setCurrentItem(matched_item)
            matched_item.setSelected(True)
            target_list.scrollToItem(matched_item)
            self._selected_slice = matched_slice
        finally:
            self._syncing_selection = False

        if emit_signal:
            self.asset_selected.emit(matched_slice)
        return True

    def _populate_list(
        self,
        list_widget: QListWidget,
        entries: tuple[AssetEntry, ...],
    ) -> None:
        sorted_entries = sorted(
            entries,
            key=lambda entry: (entry.asset_file.casefold(), entry.asset_file),
        )
        for entry in sorted_entries:
            sorted_slices = sorted(entry.tiles, key=lambda item: item.tile_index)
            for tile_slice in sorted_slices:
                pixmap = self._pixmap_for_slice(entry, tile_slice)
                item = QListWidgetItem(QIcon(pixmap), "")
                item.setData(TILE_SLICE_ROLE, tile_slice)
                item.setToolTip(self._format_tooltip(tile_slice))
                item.setSizeHint(QSize(DEFAULT_GRID_SIZE, DEFAULT_GRID_SIZE))
                list_widget.addItem(item)

    def _pixmap_for_slice(self, entry: AssetEntry, tile_slice: TileSlice) -> QPixmap:
        cache_key = (
            tile_slice.asset_kind,
            tile_slice.asset_file,
            tile_slice.tile_index,
        )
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

    @staticmethod
    def _format_tooltip(tile_slice: TileSlice) -> str:
        return f"{tile_slice.asset_file} (#{tile_slice.tile_index})"

    def _on_autotile_item_clicked(self, item: QListWidgetItem) -> None:
        self._handle_item_clicked(item, other_list=self.tiles_list)

    def _on_tile_item_clicked(self, item: QListWidgetItem) -> None:
        self._handle_item_clicked(item, other_list=self.autotiles_list)

    def _handle_item_clicked(
        self,
        item: QListWidgetItem,
        *,
        other_list: QListWidget,
    ) -> None:
        if self._syncing_selection:
            return
        tile_slice = item.data(TILE_SLICE_ROLE)
        if not isinstance(tile_slice, TileSlice):
            return
        self._syncing_selection = True
        try:
            other_list.clearSelection()
            other_list.setCurrentItem(None)
            self._selected_slice = tile_slice
        finally:
            self._syncing_selection = False
        self.asset_selected.emit(tile_slice)
