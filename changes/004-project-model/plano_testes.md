# Plano de Testes — `004` Árvore de Mapas do Projeto

## 1. Testes Unitários (`tests/unit/test_project_model.py`)
Todos os testes devem usar apenas `tmp_path` e instâncias reais de `Project`, `MapNode` e `core.map_model` (sem mocks do alvo).

1. **Schema e validação:**
   - `validate_project_dict` aceita dicionário gerado por `Project.create_default(...).to_dict()`.
   - Rejeita payload sem `schema_version`, sem `name`, sem `maps`, com `additionalProperties` ou com `order` negativo.
2. **Criação e consulta:**
   - `Project.create_default("Meu Jogo")` cria estrutura válida com `maps/` relativo correto.
   - `create_map` na raiz e aninhado (`World` → `Continente` → `Vila`).
   - `get_map_path` retorna `"World > Continente > Vila"`.
   - `iter_maps_preorder()` / `list_maps()` retorna exatamente a ordem hierárquica esperada.
3. **Renomeação, duplicação e remoção:**
   - `rename_map` atualiza o nome e rejeita nome vazio.
   - `duplicate_map(..., include_children=False)` cria novo `id`, mantém o mesmo pai e copia o arquivo JSON em `maps/`.
   - `duplicate_map(..., include_children=True)` duplica a subárvore inteira com novos `id`s e copia todos os arquivos JSON correspondentes.
   - `remove_map` remove o nó e todos os descendentes; com `delete_files=True`, remove os arquivos em `maps/`.
4. **Movimentação e prevenção de ciclos:**
   - Mover nó entre pais diferentes atualiza `parent_id` e normaliza `order` dos irmãos.
   - Promover nó filho para raiz (`new_parent_id=None`).
   - Reordenar irmãos (`order=0`, `order=2`, etc.).
   - Tentar mover um mapa para si mesmo levanta `ValueError` e preserva a árvore intacta.
   - Tentar mover um mapa para um filho ou neto levanta `ValueError` e preserva a árvore intacta.
5. **Persistência e segurança:**
   - Round-trip `save_project` → `load_project` (passando diretório e passando caminho para `project.json`).
   - Rejeição de `file` com `..` ou caminho absoluto (proteção contra *path traversal*).
   - Integração real criando um `HexMap`, salvando via `core.map_model.save_map` em `maps/<id>.json` e recarregando via helper do projeto/`load_map`.

## 2. Testes de UI (`tests/ui/`)
- Como a mudança `004` é restrita a `core/project_model.py` (a UI da Árvore de Mapas pertence à mudança `012`), **nenhum novo teste de UI específico é exigido aqui**, mantendo o smoke test existente (`EditorMainWindow()`) e todos os testes em `tests/ui/` verdes durante `verify_all.py`.

## 3. Verificação Automatizada
Executar ao final da implementação:
```powershell
.venv\Scripts\python.exe scripts/verify_all.py
```
Critério de sucesso: código de saída `0`.
