# Plano de Testes — `009` Balde em Lote (*Flood Fill*) (`F`)

## 1. Testes Unitários (`tests/unit/test_flood_fill.py`)
Todos executados sem GUI, validando diretamente `core/flood_fill.py`:

1. **Preenchimento básico de região vazia:**
   - Mapa vazio `5x5`; aplicar balde com autotile em `(2, 2)`.
   - Verificar que as 25 células foram preenchidas e `undo_count == 1`.
2. **Preenchimento de região cercada (ilha):**
   - Criar uma borda fechada de outro terreno ao redor de uma sub-região interna.
   - Aplicar balde no interior e confirmar que apenas as células internas foram alteradas e a borda permaneceu intacta.
3. **Execução em lote (recálculo único de autotile):**
   - Usar um *spy* ou contador em volta de `update_region_autotiles` para confirmar que foi chamado **exatamente 1 vez** durante um preenchimento de múltiplas células (sem mockar o comportamento real do algoritmo).
   - Confirmar que os `autotile_mask` da região preenchida e das bordas vizinhas batem com `compute_autotile_mask`.
4. **Undo/Redo de operação inteira em 1 passo:**
   - Após o balde, chamar `history.undo()` 1 vez e confirmar que **todas** as células e seus `autotile_mask` voltaram ao estado original.
   - Chamar `history.redo()` 1 vez e confirmar que **todas** as células e seus `autotile_mask` retornaram ao estado preenchido.
5. **Camada travada (`layer.locked = True`):**
   - Tentar aplicar balde em camada travada.
   - Confirmar que nenhuma célula mudou e `history.undo_count` permaneceu inalterado.
6. **No-op (mesmo tile já aplicado):**
   - Aplicar balde em célula que já possui o mesmo autotile (mesmo `asset_kind`, `asset_file`, `tile_index`).
   - Confirmar que nenhuma alteração foi feita e `history.undo_count` não aumentou.
7. **Coordenada inicial fora dos limites:**
   - Testar `(-1, 0)` e `(width, height)`.
   - Confirmar *no-op* sem exceção e sem poluir o histórico.
8. **Compatibilidade com tiles fixos (`asset_kind == "tile"`):**
   - Preencher região com tile fixo e também substituir região de tiles fixos por autotile (e vice-versa).
   - Confirmar que tiles fixos não recebem `autotile_mask` indevido.
9. **Área grande (algoritmo iterativo sem estouro de pilha):**
   - Mapa grande (ex.: `60x60` = 3.600 células vazias) preenchido em lote sem `RecursionError`.

## 2. Testes de Interface Real (`tests/ui/test_flood_fill_ui.py`)
Usando `pytest-qt` abrindo `EditorMainWindow()` real, **sem** mockar o alvo nem chamar métodos `_privados`:

1. **Botão Balde, tooltip e atalho `F`:**
   - Verificar que o botão **Balde** existe na toolbar, possui tooltip mencionando `F` e é acionado tanto por clique quanto pelo atalho de teclado `F`.
2. **Clique real no canvas + Undo/Redo (`Ctrl+Z` / `Ctrl+Y`):**
   - Ativar a ferramenta Balde via atalho `F` (ou botão na toolbar).
   - Clicar em uma célula do canvas via `qtbot.mouseClick`.
   - Verificar que a região conectada foi preenchida na camada ativa com `autotile_mask` corretos.
   - Acionar Undo (`Ctrl+Z`) e confirmar que o balde inteiro foi desfeito em 1 passo.
   - Acionar Redo (`Ctrl+Y`) e confirmar que o balde inteiro foi refeito em 1 passo.

## 3. Verificação Automatizada
Executar no ambiente virtual do projeto:

```powershell
.venv\Scripts\python.exe scripts/verify_all.py
```

Critério: código de saída `0` (arquitetura, lint/typecheck se aplicável, testes unitários, testes de UI e smoke test).
