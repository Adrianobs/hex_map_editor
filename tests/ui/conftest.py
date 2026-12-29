"""Fixtures e utilitários para testes reais de UI com pytest-qt."""

from __future__ import annotations

import os
from collections.abc import Callable

import pytest
from pytestqt.qtbot import QtBot


def get_ui_slow_mo_ms() -> int:
    """Lê ``UI_SLOW_MO_MS`` do ambiente (padrão ``0`` para execução rápida)."""
    raw = os.environ.get("UI_SLOW_MO_MS", "0").strip()
    try:
        value = int(raw)
    except ValueError:
        return 0
    return max(0, value)


@pytest.fixture
def ui_pause(qtbot: QtBot) -> Callable[[int | None], None]:
    """Pausa opcional entre ações de UI controlada por ``UI_SLOW_MO_MS``.

    Quando ``UI_SLOW_MO_MS`` é ``0`` (padrão), não realiza nenhuma espera,
    mantendo ``verify_all.py`` rápido.
    """
    default_ms = get_ui_slow_mo_ms()

    def _pause(ms: int | None = None) -> None:
        delay = default_ms if ms is None else max(0, ms)
        if delay > 0:
            qtbot.wait(delay)

    return _pause
