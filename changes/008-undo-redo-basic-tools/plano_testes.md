# Plano de Testes — Mudança `008`: Undo/Redo Stack e Ferramentas Básicas

## 1. Testes Unitários (`tests/unit/test_history.py`)
Cobrindo `core/history.py` em Python puro (sem Qt):
1. **Estado inicial e `clear()`**: pilha vazia inicia com `can_undo == False`, `can_redo == False`; `undo()`/`redo()` retornam `False`; `clear()` reseta ambas as pilhas.
2. **Push, Undo e Redo simples**: aplicar uma alteração de tile, desfazer restaura `None` (ou tile anterior), refazer reaplica o novo tile.
3. **Invalidação de Redo**: após `undo()`, novo `push()` limpa a pilha de `redo` (`can_redo == False`).
4. **Limite `max_size`**: com `max_size=3`, empilhar 5 comandos mantém apenas os 3 mais recentes.
5. **Transação em lote**: `begin_transaction()` + múltiplas alterações + `commit_transaction()` gera **1 única entrada** no histórico; um único `undo()` reverte todas as células e um único `redo()` reaplica todas.
6. **Transação vazia e cancelada**: `commit_transaction()` sem alterações ou após `cancel_transaction()` não adiciona entrada ao histórico.
7. **Consistência de `autotile_mask` no Undo/Redo**: pintar e apagar autotiles adjacentes atualiza máscaras dos 6 vizinhos no `apply()`, restaura corretamente no `undo()` e reaplica corretamente no `redo()`.
8. **Camada bloqueada (`locked=True`)**: tentar aplicar/reverter comando em camada bloqueada levanta `PermissionError` sem alterar os tiles.
9. **Fronteira arquitetural**: garantir que `core.history` não importa `PySide6`, `PyQt*` ou `editor`.

## 2. Testes de UI Real com `pytest-qt` (`tests/ui/test_basic_tools_ui.py`)
Abrindo `EditorMainWindow()` real, **sem mockar o alvo nem chamar métodos `_privados`**:
1. **Toolbar e atalhos iniciais**: verificar presença das ações `Pincel (B)`, `Borracha (E)`, `Conta-gotas (I)`, `Desfazer (Ctrl+Z)` e `Refazer (Ctrl+Y)`, com `Desfazer` e `Refazer` inicialmente desabilitados.
2. **Seleção de ferramenta por atalho/ação**: acionar `B`, `E` e `I` e confirmar exclusividade das ações checkáveis.
3. **Pincel (`B`) com arraste contínuo + `Ctrl+Z` / `Ctrl+Y`**: simular clique, movimento sobre múltiplos hexágonos e liberação do mouse via `qtbot.mousePress` / `mouseMove` / `mouseRelease`; verificar que todas as células do traço foram preenchidas, que `Desfazer` ficou habilitado, e que **1 único `Ctrl+Z`** reverte todo o traço (e `Ctrl+Y` reaplica).
4. **Borracha (`E`) com recálculo de autotiles**: com autotiles adjacentes pintados, apagar uma célula com a borracha e verificar atualização do `autotile_mask` do vizinho; desfazer com `Ctrl+Z` restaura o tile e a máscara do vizinho.
5. **Conta-gotas (`I` e `Alt+Clique`)**: clicar sobre célula com tile e verificar sincronização do asset ativo sem alterar o mapa nem habilitar `Desfazer`.
6. **Camada travada (`locked=True`)**: tentar pintar e apagar em camada travada; confirmar que o mapa não muda e `Desfazer` permanece desabilitado.

## 3. Verificação Final
- Executar `.venv\Scripts\python.exe scripts/verify_all.py` (ruff, check_architecture, unit tests, UI tests e smoke test).
