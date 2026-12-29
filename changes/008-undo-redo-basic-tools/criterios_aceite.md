# Critérios de Aceite — Mudança `008`: Undo/Redo Stack e Ferramentas Básicas

## 1. `UndoRedoStack` e Comandos (`core/history.py`)
- [ ] `core/history.py` não importa `PySide6`, `PyQt*` nem `editor`.
- [ ] `UndoRedoStack` expõe `undo()`, `redo()`, `can_undo`, `can_redo`, `clear()` e `max_size` opcional.
- [ ] Novo comando empilhado após um `undo()` descarta a pilha de `redo`.
- [ ] Quando `max_size` é definido e ultrapassado, as entradas mais antigas são descartadas sem quebrar `undo()`/`redo()`.
- [ ] Transações (`begin_transaction` / `commit_transaction` / `cancel_transaction`) agrupam múltiplas alterações de células em **1 única entrada** de Undo/Redo (compatível com o *flood fill* em lote da mudança `009`).
- [ ] Transação sem alterações efetivas não cria entrada vazia no histórico.
- [ ] Ao executar `undo()` e `redo()`, `autotile_mask` é recalculado corretamente nas células afetadas e nos seus 6 vizinhos diretos.
- [ ] Operar sobre uma camada com `locked=True` não muta a camada e levanta `PermissionError` no `core/`.

## 2. Ferramentas Básicas (`editor/canvas.py` e `editor/app.py`)
- [ ] **Pincel (`B`)**: clique simples e arraste contínuo pintam múltiplos hexágonos na camada ativa (respeitando `locked`), atualizam autotiles locais e registram o traço inteiro como **1 única operação** no `UndoRedoStack` ao soltar o mouse.
- [ ] **Borracha (`E`)**: clique simples e arraste contínuo removem tiles da camada ativa (respeitando `locked`), recalculam bordas vizinhas de autotiles e registram a passada inteira como **1 única operação** no `UndoRedoStack` ao soltar o mouse.
- [ ] **Conta-gotas (`I` ou `Alt+Clique`)**: seleciona o tile/autotile sob o cursor na camada ativa (ou na camada visível mais alta com conteúdo, se a ativa estiver vazia na célula) e sincroniza o asset ativo sem alterar o mapa nem criar entrada de Undo.
- [ ] Em camada `locked=True`, Pincel e Borracha não alteram células nem adicionam entradas ao `UndoRedoStack`.

## 3. Toolbar e Atalhos (`EditorMainWindow`)
- [ ] Toolbar exibe botões/ações para: `Pincel (B)`, `Borracha (E)`, `Conta-gotas (I)`, `Desfazer (Ctrl+Z)` e `Refazer (Ctrl+Y)`.
- [ ] Ferramentas `B`, `E` e `I` são exclusivas (apenas uma ativa por vez).
- [ ] `Desfazer (Ctrl+Z)` e `Refazer (Ctrl+Y)` ficam corretamente habilitados/desabilitados conforme `can_undo` e `can_redo`.

## 4. Verificação Geral
- [ ] `python scripts/verify_all.py` passa com código de saída `0`.
