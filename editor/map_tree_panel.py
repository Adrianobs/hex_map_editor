"""Painel de árvore hierárquica de mapas estilo RPG Maker."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QPoint, Qt, Signal
from PySide6.QtWidgets import (
    QHBoxLayout,
    QInputDialog,
    QMenu,
    QToolButton,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from core.project_model import MapNode, Project


class MapTreePanel(QWidget):
    """Árvore hierárquica de mapas baseada em ``core.project_model.Project``."""

    map_selected = Signal(str)
    project_changed = Signal()
    map_created = Signal(str)
    map_duplicated = Signal(str, str)
    map_removed = Signal(list)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("map_tree_panel")

        self._project: Project | None = None
        self._project_dir: Path | None = None
        self._selected_map_id: str | None = None
        self._items_by_id: dict[str, QTreeWidgetItem] = {}
        self._syncing: bool = False
        self._last_error: str | None = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(2, 2, 2, 2)
        layout.setSpacing(4)

        actions_row = QHBoxLayout()
        actions_row.setContentsMargins(0, 0, 0, 0)
        actions_row.setSpacing(2)

        self.add_root_map_button = QToolButton(self)
        self.add_root_map_button.setObjectName("add_root_map_button")
        self.add_root_map_button.setText("+M")
        self.add_root_map_button.setToolTip("Novo Mapa Raiz")
        self.add_root_map_button.clicked.connect(lambda: self.create_root_map())
        actions_row.addWidget(self.add_root_map_button)

        self.add_child_map_button = QToolButton(self)
        self.add_child_map_button.setObjectName("add_child_map_button")
        self.add_child_map_button.setText("+S")
        self.add_child_map_button.setToolTip("Novo Submapa (filho do selecionado)")
        self.add_child_map_button.clicked.connect(lambda: self.create_child_map())
        actions_row.addWidget(self.add_child_map_button)

        self.rename_map_button = QToolButton(self)
        self.rename_map_button.setObjectName("rename_map_button")
        self.rename_map_button.setText("Ren.")
        self.rename_map_button.setToolTip("Renomear Mapa")
        self.rename_map_button.clicked.connect(self._on_rename_clicked)
        actions_row.addWidget(self.rename_map_button)

        self.duplicate_map_button = QToolButton(self)
        self.duplicate_map_button.setObjectName("duplicate_map_button")
        self.duplicate_map_button.setText("Dup.")
        self.duplicate_map_button.setToolTip("Duplicar Mapa")
        self.duplicate_map_button.clicked.connect(self.duplicate_selected_map)
        actions_row.addWidget(self.duplicate_map_button)

        self.delete_map_button = QToolButton(self)
        self.delete_map_button.setObjectName("delete_map_button")
        self.delete_map_button.setText("Del")
        self.delete_map_button.setToolTip("Excluir Mapa")
        self.delete_map_button.clicked.connect(self.delete_selected_map)
        actions_row.addWidget(self.delete_map_button)

        self.move_up_button = QToolButton(self)
        self.move_up_button.setObjectName("move_map_up_button")
        self.move_up_button.setText("↑")
        self.move_up_button.setToolTip("Mover mapa para cima")
        self.move_up_button.clicked.connect(self.move_selected_up)
        actions_row.addWidget(self.move_up_button)

        self.move_down_button = QToolButton(self)
        self.move_down_button.setObjectName("move_map_down_button")
        self.move_down_button.setText("↓")
        self.move_down_button.setToolTip("Mover mapa para baixo")
        self.move_down_button.clicked.connect(self.move_selected_down)
        actions_row.addWidget(self.move_down_button)

        actions_row.addStretch(1)
        layout.addLayout(actions_row)

        self.tree_widget = QTreeWidget(self)
        self.tree_widget.setObjectName("map_tree_widget")
        self.tree_widget.setHeaderHidden(True)
        self.tree_widget.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.tree_widget.customContextMenuRequested.connect(self._on_context_menu)
        self.tree_widget.currentItemChanged.connect(self._on_current_item_changed)
        layout.addWidget(self.tree_widget, 1)

        self._update_action_states()

    @property
    def project(self) -> Project | None:
        return self._project

    @property
    def selected_map_id(self) -> str | None:
        return self._selected_map_id

    @property
    def last_error(self) -> str | None:
        return self._last_error

    def item_for_map(self, map_id: str) -> QTreeWidgetItem | None:
        return self._items_by_id.get(map_id)

    def set_project(
        self,
        project: Project | None,
        active_map_id: str | None = None,
        project_dir: Path | None = None,
    ) -> None:
        """Define o projeto exibido na árvore de mapas."""
        self._project = project
        self._project_dir = project_dir
        if project is None:
            self._selected_map_id = None
        else:
            all_maps = project.list_maps()
            valid_ids = {node.id for node in all_maps}
            if active_map_id in valid_ids:
                self._selected_map_id = active_map_id
            elif self._selected_map_id in valid_ids:
                pass
            else:
                self._selected_map_id = all_maps[0].id if all_maps else None
        self.refresh()

    def refresh(self) -> None:
        """Reconstrói a árvore respeitando ``parent_id`` e ``order`` do projeto."""
        self._syncing = True
        try:
            self.tree_widget.clear()
            self._items_by_id.clear()
            if self._project is None:
                return

            def _add_nodes(
                nodes: list[MapNode],
                parent_item: QTreeWidgetItem | None,
            ) -> None:
                for node in sorted(nodes, key=lambda item: item.order):
                    item = QTreeWidgetItem([node.name])
                    item.setData(0, Qt.ItemDataRole.UserRole, node.id)
                    if parent_item is None:
                        self.tree_widget.addTopLevelItem(item)
                    else:
                        parent_item.addChild(item)
                    self._items_by_id[node.id] = item
                    _add_nodes(node.children, item)

            _add_nodes(self._project.maps, None)
            self.tree_widget.expandAll()

            if self._selected_map_id is not None:
                target = self._items_by_id.get(self._selected_map_id)
                if target is not None:
                    self.tree_widget.setCurrentItem(target)
        finally:
            self._syncing = False
        self._update_action_states()

    def select_map(self, map_id: str, *, emit_signal: bool = True) -> bool:
        """Seleciona um mapa na árvore pelo ``map_id``."""
        item = self._items_by_id.get(map_id)
        if item is None:
            return False
        self._selected_map_id = map_id
        self._syncing = True
        try:
            self.tree_widget.setCurrentItem(item)
        finally:
            self._syncing = False
        self._update_action_states()
        if emit_signal:
            self.map_selected.emit(map_id)
        return True

    def _next_default_name(self, prefix: str) -> str:
        assert self._project is not None
        count = len(self._project.list_maps()) + 1
        return f"{prefix} {count:03d}"

    def create_root_map(self, name: str | None = None) -> MapNode | None:
        """Cria um novo mapa raiz via ``Project.create_map``."""
        if self._project is None:
            return None
        resolved_name = (
            name.strip()
            if isinstance(name, str) and name.strip()
            else self._next_default_name("Mapa")
        )
        node = self._project.create_map(resolved_name, parent_id=None)
        self._selected_map_id = node.id
        self.refresh()
        self.map_created.emit(node.id)
        self.project_changed.emit()
        self.map_selected.emit(node.id)
        return node

    def create_child_map(
        self,
        parent_id: str | None = None,
        name: str | None = None,
    ) -> MapNode | None:
        """Cria um novo submapa filho de ``parent_id`` (ou do mapa selecionado)."""
        if self._project is None:
            return None
        target_parent = parent_id if parent_id is not None else self._selected_map_id
        if target_parent is None:
            return None
        resolved_name = (
            name.strip()
            if isinstance(name, str) and name.strip()
            else self._next_default_name("Submapa")
        )
        node = self._project.create_map(resolved_name, parent_id=target_parent)
        self._selected_map_id = node.id
        self.refresh()
        self.map_created.emit(node.id)
        self.project_changed.emit()
        self.map_selected.emit(node.id)
        return node

    def rename_map(self, map_id: str, new_name: str) -> MapNode | None:
        """Renomeia um mapa via ``Project.rename_map``."""
        if self._project is None:
            return None
        cleaned = new_name.strip()
        if not cleaned:
            return None
        node = self._project.rename_map(map_id, cleaned)
        self.refresh()
        self.project_changed.emit()
        return node

    def duplicate_selected_map(self, *, include_children: bool = False) -> MapNode | None:
        """Duplica o mapa selecionado via ``Project.duplicate_map``."""
        if self._project is None or self._selected_map_id is None:
            return None
        source_id = self._selected_map_id
        cloned = self._project.duplicate_map(
            source_id,
            include_children=include_children,
            project_dir=self._project_dir,
        )
        self._selected_map_id = cloned.id
        self.refresh()
        self.map_duplicated.emit(source_id, cloned.id)
        self.project_changed.emit()
        self.map_selected.emit(cloned.id)
        return cloned

    def _subtree_size(self, node: MapNode) -> int:
        return 1 + sum(self._subtree_size(child) for child in node.children)

    def _can_delete_selected(self) -> bool:
        if self._project is None or self._selected_map_id is None:
            return False
        total = len(self._project.list_maps())
        if total <= 1:
            return False
        node = self._project.get_node(self._selected_map_id)
        return self._subtree_size(node) < total

    def delete_selected_map(self) -> list[MapNode]:
        """Remove o mapa selecionado (impedindo deixar o projeto vazio)."""
        if not self._can_delete_selected():
            return []
        assert self._project is not None
        assert self._selected_map_id is not None
        removed = self._project.remove_map(
            self._selected_map_id,
            delete_files=self._project_dir is not None,
            project_dir=self._project_dir,
        )
        remaining = self._project.list_maps()
        self._selected_map_id = remaining[0].id if remaining else None
        self.refresh()
        self.map_removed.emit([node.id for node in removed])
        self.project_changed.emit()
        if self._selected_map_id is not None:
            self.map_selected.emit(self._selected_map_id)
        return removed

    def move_map(
        self,
        map_id: str,
        new_parent_id: str | None = None,
        order: int | None = None,
    ) -> bool:
        """Move/reordena um mapa delegando validação e prevenção de ciclos ao ``Project``."""
        if self._project is None:
            return False
        try:
            self._project.move_map(map_id, new_parent_id=new_parent_id, order=order)
        except (ValueError, KeyError) as exc:
            self._last_error = str(exc)
            return False
        self._last_error = None
        self.refresh()
        self.project_changed.emit()
        return True

    def move_selected_up(self) -> bool:
        """Move o mapa selecionado uma posição acima entre seus irmãos."""
        if self._project is None or self._selected_map_id is None:
            return False
        node = self._project.get_node(self._selected_map_id)
        if node.order <= 0:
            return False
        return self.move_map(node.id, new_parent_id=node.parent_id, order=node.order - 1)

    def move_selected_down(self) -> bool:
        """Move o mapa selecionado uma posição abaixo entre seus irmãos."""
        if self._project is None or self._selected_map_id is None:
            return False
        node = self._project.get_node(self._selected_map_id)
        siblings = self._project.get_children(node.parent_id)
        if node.order >= len(siblings) - 1:
            return False
        return self.move_map(node.id, new_parent_id=node.parent_id, order=node.order + 1)

    def _on_rename_clicked(self) -> None:
        if self._project is None or self._selected_map_id is None:
            return
        node = self._project.get_node(self._selected_map_id)
        new_name, ok = QInputDialog.getText(
            self,
            "Renomear Mapa",
            "Novo nome do mapa:",
            text=node.name,
        )
        if ok and new_name.strip():
            self.rename_map(node.id, new_name)

    def _on_context_menu(self, pos: QPoint) -> None:
        if self._project is None:
            return
        menu = QMenu(self)
        act_root = menu.addAction("Novo Mapa Raiz")
        act_child = menu.addAction("Novo Submapa")
        act_rename = menu.addAction("Renomear")
        act_dup = menu.addAction("Duplicar")
        act_del = menu.addAction("Excluir")

        has_sel = self._selected_map_id is not None
        act_child.setEnabled(has_sel)
        act_rename.setEnabled(has_sel)
        act_dup.setEnabled(has_sel)
        act_del.setEnabled(self._can_delete_selected())

        chosen = menu.exec(self.tree_widget.viewport().mapToGlobal(pos))
        if chosen == act_root:
            self.create_root_map()
        elif chosen == act_child:
            self.create_child_map()
        elif chosen == act_rename:
            self._on_rename_clicked()
        elif chosen == act_dup:
            self.duplicate_selected_map()
        elif chosen == act_del:
            self.delete_selected_map()

    def _on_current_item_changed(
        self,
        current: QTreeWidgetItem | None,
        previous: QTreeWidgetItem | None,
    ) -> None:
        del previous
        if self._syncing or current is None:
            return
        map_id = current.data(0, Qt.ItemDataRole.UserRole)
        if isinstance(map_id, str) and map_id != self._selected_map_id:
            self._selected_map_id = map_id
            self._update_action_states()
            self.map_selected.emit(map_id)

    def _update_action_states(self) -> None:
        has_project = self._project is not None
        has_sel = has_project and self._selected_map_id is not None
        self.add_root_map_button.setEnabled(has_project)
        self.add_child_map_button.setEnabled(has_sel)
        self.rename_map_button.setEnabled(has_sel)
        self.duplicate_map_button.setEnabled(has_sel)
        self.delete_map_button.setEnabled(self._can_delete_selected())

        can_up = False
        can_down = False
        if has_sel and self._project is not None and self._selected_map_id is not None:
            node = self._project.get_node(self._selected_map_id)
            siblings = self._project.get_children(node.parent_id)
            can_up = node.order > 0
            can_down = node.order < len(siblings) - 1
        self.move_up_button.setEnabled(can_up)
        self.move_down_button.setEnabled(can_down)
