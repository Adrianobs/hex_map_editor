# Plano de Testes — Mudança `015`: Exportação JSON/PNG e Polimento Final de Toolbar/Atalhos

## 1. Testes Unitários (`tests/unit/test_export.py`)
- **Serialização e validação JSON**:
  - Salvar um `HexMap` com múltiplas camadas e tiles (`scale > 1.0`, `offset_x`, `offset_y`, `anchor="bottom_center"`) via `save_map()` e validar com `validate_map_dict()` + round-trip via `load_map()`.
  - Garantir que um dicionário inválido (ex.: `iso_y_scale` fora da faixa ou `layers` ausente) levanta erro de validação.
  - Garantir que caminho sem permissão / diretório inválido levanta `OSError` / `PermissionError`.
- **Renderização PNG do mapa completo**:
  - Gerar PNG com `transparent_background=True` e verificar via `QImage` que o formato possui canal alpha e que o canto vazio tem `alpha == 0`.
  - Gerar PNG com `transparent_background=False` e `background_color` específica e verificar que o canto vazio corresponde à cor escolhida.
  - Verificar que `include_grid=True` e `include_grid=False` produzem imagens distintas em um mapa vazio.
  - Verificar que camada com `visible=False` não é renderizada e camada com `visible=True` é renderizada.
  - Verificar que o tamanho da imagem cobre o mapa completo independentemente do zoom/pan atual da viewport.

## 2. Testes de UI Real (`tests/ui/test_export_dialog_and_polish.py`)
Usando `pytest-qt` com `EditorMainWindow()` real, **sem mockar o alvo nem chamar métodos `_privados`**:
- **Abertura e controles do `ExportDialog`**:
  - Abrir via ação do menu/toolbar (`Exportar...` / `Ctrl+E`).
  - Alternar entre `JSON` e `PNG` e verificar que as opções de PNG ficam desabilitadas/ocultas no modo `JSON` e habilitadas no modo `PNG`.
- **Fluxo de exportação JSON pela UI**:
  - Exportar o mapa ativo para `tmp_path / "mapa.json"`, confirmar que o arquivo existe e é válido contra `schemas/map.schema.json`.
- **Fluxo de exportação PNG pela UI**:
  - Exportar com fundo transparente para `tmp_path / "mapa_rgba.png"` e confirmar que o arquivo existe e possui transparência real.
  - Exportar com fundo sólido e confirmar que o arquivo existe.
- **Polimento de Toolbar e Atalhos**:
  - Verificar que todas as ações obrigatórias existem na toolbar/menus com texto/tooltip não vazio.
  - Validar atalhos `B`, `E`, `F`, `G`, `Ctrl+Z`, `Ctrl+Y`, `Ctrl+C`, `Ctrl+V` e Conta-gotas via `qtbot` / propriedades `shortcut()`.

## 3. Verificação Geral
- Executar `.venv\Scripts\python.exe scripts/verify_all.py` (arquitetura, lint/format, pytest unit + UI e smoke test `python -m editor`) e confirmar código de saída `0`.
