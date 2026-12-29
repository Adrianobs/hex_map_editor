"""Teste unitário placeholder para validar o pacote core/ no bootstrap."""

import core


def test_core_package_importable() -> None:
    assert core is not None
    assert isinstance(core.__all__, list)
