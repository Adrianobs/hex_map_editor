# Proposta — `004` Árvore de Mapas do Projeto (`core/project_model.py`)

## 1. Contexto e Objetivo
Implementar o modelo de projeto em Python puro (`core/project_model.py`) para gerenciar uma **árvore hierárquica de mapas estilo RPG Maker** (ex.: `World > Continente > Vila > Taverna`), validada contra `schemas/project.schema.json` e integrada diretamente com `core.map_model` (`save_map` / `load_map`), sem duplicar lógica de serialização de mapas.

## 2. Escopo
### Incluído
- Módulo `core/project_model.py` (sem qualquer import de `PySide6`, `PyQt*` ou `editor`).
- Dataclasses `MapNode` e `Project`, alinhadas com `schemas/project.schema.json`:
  - `schema_version` (`"1.0.0"`), `name`, `maps` (lista raiz de `MapNode`).
  - Cada `MapNode` contém `id`, `name`, `file` (caminho relativo validado dentro de `maps/`), `parent_id` (`str | None`), `children` (lista de `MapNode` aninhados ou IDs suportados na leitura) e `order` (`int >= 0`).
- Estrutura em disco:
  - `<project_dir>/project.json`
  - `<project_dir>/maps/<id>.json` (caminho relativo validado contra *path traversal* `..` e caminhos absolutos).
- Operações essenciais sobre a árvore:
  - `Project.create_default(name, ...)` — cria um projeto válido com um mapa inicial raiz opcional/padrão (ou pronto para receber mapas).
  - `create_map(name, *, parent_id=None, map_id=None, order=None, ...)` — cria um novo nó (raiz ou filho de `parent_id`) com ID único e reordena irmãos.
  - `rename_map(map_id, new_name)` — renomeia um nó existente validando nome não vazio.
  - `duplicate_map(map_id, *, include_children=False, project_dir=None, new_name=None)` — gera novo(s) `id`(s), duplica o nó (ou toda a subárvore quando `include_children=True`) e copia o(s) arquivo(s) JSON correspondente(s) em `maps/` quando `project_dir` é informado.
  - `remove_map(map_id, *, delete_files=False, project_dir=None)` — remove o mapa e **toda a sua subárvore descendente** (comportamento determinístico e seguro estilo RPG Maker), opcionalmente removendo os arquivos JSON em `maps/`.
  - `move_map(map_id, new_parent_id=None, order=None)` — move, aninha ou reordena um mapa atualizando `parent_id` e `order` dos irmãos afetados, **prevenindo ciclos** (não permite mover um mapa para dentro de si mesmo ou de qualquer descendente).
  - `iter_maps_preorder()` / `list_maps()` — lista todos os mapas em ordem hierárquica de árvore (pré-ordem, respeitando `order` entre irmãos).
  - `get_map_path(map_id, separator=" > ")` — retorna o caminho hierárquico completo (ex.: `"World > Continente > Vila"`).
- Persistência e validação:
  - `validate_project_dict(data)` usando `jsonschema.Draft202012Validator` com `schemas/project.schema.json`.
  - `save_project(project, path)` / `load_project(path)` aceitando tanto o diretório do projeto quanto o caminho direto para `project.json`.
  - Integração direta com `core.map_model.save_map` e `core.map_model.load_map` para criar/carregar mapas individuais a partir de um nó da árvore.

### Fora de Escopo
- Interface gráfica da árvore de mapas na barra lateral (`editor/`), prevista na mudança `012`.
- Catálogo global de assets (`core/asset_catalog.py`), previsto na mudança `005`.
- Qualquer código de `runtime/`, `pygame-ce`, colisão, eventos ou variáveis de jogo.

## 3. Decisões de Design
1. **Remoção de nós com filhos:** remover a subárvore inteira de forma explícita (`remove_map`), evitando nós órfãos ou reparentamento inesperado.
2. **Prevenção de ciclos:** `move_map` valida se `new_parent_id` é igual a `map_id` ou está no conjunto de descendentes de `map_id`; em caso positivo, levanta `ValueError`.
3. **Segurança de caminhos:** `_validate_relative_map_file(file)` exige caminho relativo normalizado dentro de `maps/` sem `..` nem caminho absoluto, prevenindo *path traversal*.
4. **Serialização canônica:** ao salvar em `project.json`, `children` é sempre serializado como lista de objetos `map_node` ordenados por `order`, garantindo compatibilidade estrita com `schemas/project.schema.json`.
5. **Reaproveitamento de `core.map_model`:** nenhuma lógica de schema ou serialização de mapa é duplicada; criação e leitura dos arquivos em `maps/<id>.json` delegam para `core.map_model.HexMap`, `save_map` e `load_map`.

## 4. Fronteira Arquitetural
- Todo o código novo reside em `core/project_model.py`.
- Zero imports de `PySide6`, `PyQt*` ou `editor`.
- Compatível com `scripts/check_architecture.py`.
