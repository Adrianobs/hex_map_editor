"""Histórico transacional de Undo/Redo para edições de tiles em camadas.

Módulo puro de domínio (sem dependências de GUI) que agrupa alterações de
células ``(q, r)`` em comandos reversíveis e recalcula ``autotile_mask``
localmente nas células afetadas e nos seus 6 vizinhos diretos.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace

from core.autotile import update_region_and_borders
from core.hex_math import AxialCoord
from core.map_model import HexMap, MapLayer, PlacedTile


def _clone_tile(tile: PlacedTile | None) -> PlacedTile | None:
    """Retorna uma cópia defensiva de ``tile`` ou ``None``."""
    if tile is None:
        return None
    return replace(tile)


def _resolve_layer(target: HexMap | MapLayer, layer_id: str) -> MapLayer:
    """Resolve a ``MapLayer`` alvo a partir de um ``HexMap`` ou da própria camada."""
    if isinstance(target, MapLayer):
        if target.id != layer_id:
            raise KeyError(
                f"Camada recebida ({target.id!r}) difere do comando ({layer_id!r})."
            )
        return target
    layer = target.get_layer(layer_id)
    if layer is None:
        raise KeyError(f"Camada não encontrada: {layer_id!r}.")
    return layer


@dataclass(frozen=True)
class TileChange:
    """Alteração reversível de uma única célula ``(q, r)``."""

    before: PlacedTile | None
    after: PlacedTile | None

    def __post_init__(self) -> None:
        object.__setattr__(self, "before", _clone_tile(self.before))
        object.__setattr__(self, "after", _clone_tile(self.after))


TileDelta = TileChange


@dataclass
class LayerTilesCommand:
    """Comando reversível para um lote de alterações de tiles em uma camada."""

    layer_id: str
    changes: dict[AxialCoord, TileChange] = field(default_factory=dict)
    label: str = "Editar tiles"

    def __post_init__(self) -> None:
        if not isinstance(self.layer_id, str) or not self.layer_id:
            raise ValueError("layer_id deve ser uma string não vazia.")
        self.changes = {
            (int(q), int(r)): TileChange(change.before, change.after)
            for (q, r), change in self.changes.items()
        }

    @property
    def is_empty(self) -> bool:
        """Retorna ``True`` quando não há alterações efetivas no comando."""
        return len(self.changes) == 0

    def apply(self, target: HexMap | MapLayer) -> dict[AxialCoord, int]:
        """Aplica os estados ``after`` na camada e recalcula autotiles locais."""
        layer = _resolve_layer(target, self.layer_id)
        if layer.locked:
            raise PermissionError(f"A camada {layer.id!r} está bloqueada (locked).")
        for coord, change in self.changes.items():
            if change.after is None:
                layer.tiles.pop(coord, None)
            else:
                layer.tiles[coord] = _clone_tile(change.after)  # type: ignore[assignment]
        return update_region_and_borders(layer, self.changes.keys())

    def revert(self, target: HexMap | MapLayer) -> dict[AxialCoord, int]:
        """Restaura os estados ``before`` na camada e recalcula autotiles locais."""
        layer = _resolve_layer(target, self.layer_id)
        if layer.locked:
            raise PermissionError(f"A camada {layer.id!r} está bloqueada (locked).")
        for coord, change in self.changes.items():
            if change.before is None:
                layer.tiles.pop(coord, None)
            else:
                layer.tiles[coord] = _clone_tile(change.before)  # type: ignore[assignment]
        return update_region_and_borders(layer, self.changes.keys())


BatchTileCommand = LayerTilesCommand


@dataclass
class _HistoryEntry:
    command: LayerTilesCommand
    target: HexMap | MapLayer


@dataclass
class _PendingTransaction:
    label: str
    layer: MapLayer | None = None
    layer_id: str | None = None
    first_before: dict[AxialCoord, PlacedTile | None] = field(default_factory=dict)
    latest_after: dict[AxialCoord, PlacedTile | None] = field(default_factory=dict)


class UndoRedoStack:
    """Pilha transacional de Undo/Redo para edições de tiles em mapas hexagonais."""

    def __init__(
        self,
        target: HexMap | None = None,
        *,
        max_size: int | None = None,
    ) -> None:
        if max_size is not None and max_size < 1:
            raise ValueError("max_size deve ser >= 1 quando informado.")
        self._target: HexMap | None = target
        self._max_size: int | None = max_size
        self._undo_stack: list[_HistoryEntry] = []
        self._redo_stack: list[_HistoryEntry] = []
        self._active_tx: _PendingTransaction | None = None

    @property
    def max_size(self) -> int | None:
        return self._max_size

    @property
    def can_undo(self) -> bool:
        return bool(self._undo_stack)

    @property
    def can_redo(self) -> bool:
        return bool(self._redo_stack)

    @property
    def undo_count(self) -> int:
        return len(self._undo_stack)

    @property
    def redo_count(self) -> int:
        return len(self._redo_stack)

    @property
    def in_transaction(self) -> bool:
        return self._active_tx is not None

    def set_target(self, target: HexMap | None) -> None:
        """Define o ``HexMap`` padrão usado pelos comandos da pilha."""
        self._target = target

    def clear(self) -> None:
        """Limpa as pilhas de Undo/Redo e descarta qualquer transação aberta."""
        self._undo_stack.clear()
        self._redo_stack.clear()
        self._active_tx = None

    def _trim_to_max_size(self) -> None:
        if self._max_size is not None and len(self._undo_stack) > self._max_size:
            excess = len(self._undo_stack) - self._max_size
            del self._undo_stack[:excess]

    def push(
        self,
        command: LayerTilesCommand,
        *,
        execute: bool = True,
        target: HexMap | MapLayer | None = None,
    ) -> bool:
        """Empilha um comando reversível e limpa a pilha de Redo.

        Comandos vazios são ignorados e retornam ``False``.
        """
        if command.is_empty:
            return False
        resolved_target = target if target is not None else self._target
        if resolved_target is None:
            raise ValueError(
                "Nenhum alvo (HexMap ou MapLayer) definido para o comando."
            )
        if execute:
            command.apply(resolved_target)
        self._undo_stack.append(_HistoryEntry(command=command, target=resolved_target))
        self._redo_stack.clear()
        self._trim_to_max_size()
        return True

    def begin_transaction(
        self,
        label: str = "Editar tiles",
        *,
        layer: MapLayer | None = None,
        layer_id: str | None = None,
    ) -> None:
        """Inicia uma transação para agrupar múltiplas células em 1 entrada."""
        if self._active_tx is not None:
            raise RuntimeError("Já existe uma transação ativa no UndoRedoStack.")
        resolved_layer_id = layer.id if layer is not None else layer_id
        self._active_tx = _PendingTransaction(
            label=label,
            layer=layer,
            layer_id=resolved_layer_id,
        )

    def record_tile_change(
        self,
        layer: MapLayer,
        q: int,
        r: int,
        before: PlacedTile | None,
        after: PlacedTile | None,
    ) -> None:
        """Registra a alteração de ``(q, r)`` na transação ativa."""
        if self._active_tx is None:
            raise RuntimeError("Nenhuma transação ativa para registrar alteração.")
        if self._active_tx.layer_id is None:
            self._active_tx.layer_id = layer.id
            self._active_tx.layer = layer
        elif self._active_tx.layer_id != layer.id:
            raise ValueError(
                "Uma transação deve operar sobre uma única camada "
                f"({self._active_tx.layer_id!r} != {layer.id!r})."
            )
        elif self._active_tx.layer is None:
            self._active_tx.layer = layer

        coord: AxialCoord = (int(q), int(r))
        if coord not in self._active_tx.first_before:
            self._active_tx.first_before[coord] = _clone_tile(before)
        self._active_tx.latest_after[coord] = _clone_tile(after)

    def commit_transaction(self) -> LayerTilesCommand | None:
        """Consolida a transação ativa em 1 única entrada no histórico.

        Se nenhuma célula mudou efetivamente, retorna ``None`` sem empilhar.
        """
        if self._active_tx is None:
            return None
        tx = self._active_tx
        self._active_tx = None

        if tx.layer_id is None:
            return None

        changes: dict[AxialCoord, TileChange] = {}
        for coord, initial_tile in tx.first_before.items():
            final_tile = tx.latest_after.get(coord)
            if initial_tile != final_tile:
                changes[coord] = TileChange(before=initial_tile, after=final_tile)

        if not changes:
            return None

        command = LayerTilesCommand(
            layer_id=tx.layer_id,
            changes=changes,
            label=tx.label,
        )
        target: HexMap | MapLayer | None = (
            self._target if self._target is not None else tx.layer
        )
        self.push(command, execute=False, target=target)
        return command

    def cancel_transaction(self) -> None:
        """Cancela a transação ativa sem adicionar entrada ao histórico."""
        self._active_tx = None

    def undo(self) -> bool:
        """Desfaz o último comando da pilha e move-o para Redo."""
        if not self._undo_stack:
            return False
        entry = self._undo_stack[-1]
        entry.command.revert(entry.target)
        self._undo_stack.pop()
        self._redo_stack.append(entry)
        return True

    def redo(self) -> bool:
        """Refaz o último comando desfeito e move-o de volta para Undo."""
        if not self._redo_stack:
            return False
        entry = self._redo_stack[-1]
        entry.command.apply(entry.target)
        self._redo_stack.pop()
        self._undo_stack.append(entry)
        return True

    begin = begin_transaction
    record = record_tile_change
    commit = commit_transaction
    cancel = cancel_transaction


__all__ = [
    "BatchTileCommand",
    "LayerTilesCommand",
    "TileChange",
    "TileDelta",
    "UndoRedoStack",
]
