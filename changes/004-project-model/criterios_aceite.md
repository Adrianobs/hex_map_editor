# Critérios de Aceite — `004` Árvore de Mapas do Projeto

1. **Fronteira arquitetural:** `core/project_model.py` não importa `PySide6`, `PyQt*` ou `editor`, e `python scripts/check_architecture.py` passa sem erros.
2. **Conformidade com schema:** `validate_project_dict` valida contra `schemas/project.schema.json` (Draft 2020-12) com cache via `lru_cache`; payloads inválidos (campos obrigatórios ausentes, `schema_version` inválido, propriedades extras, `order < 0`, `name`/`id`/`file` vazios) levantam `jsonschema.ValidationError`.
3. **Criação de projeto padrão:** `Project.create_default(...)` retorna um projeto válido com `schema_version == "1.0.0"`, `name` não vazio e mapa(s) raiz com `parent_id=None`, `file="maps/<id>.json"` e `order >= 0`.
4. **CRUD da árvore:**
   - Criar mapa raiz e mapa filho (`parent_id` válido); `parent_id` inexistente levanta `KeyError`/`ValueError`.
   - Renomear mapa atualiza o nome e rejeita strings vazias.
   - Duplicar mapa gera novo `id` único e, quando `include_children=True`, duplica recursivamente os descendentes preservando a hierarquia e gerando novos `id`s; quando `project_dir` é fornecido, copia o(s) arquivo(s) JSON em `maps/`.
   - Remover mapa remove o nó e toda a sua subárvore descendente; se `delete_files=True` e `project_dir` informado, apaga os arquivos JSON correspondentes.
5. **Movimentação e prevenção de ciclos:**
   - `move_map` permite mover para outro pai, promover para raiz (`new_parent_id=None`) e reordenar entre irmãos mantendo `order` consistente (`0..n-1`).
   - Mover um mapa para dentro de si mesmo ou de qualquer descendente levanta `ValueError` sem corromper a árvore.
6. **Consulta em árvore:**
   - `iter_maps_preorder()` / `list_maps()` retorna os mapas na ordem exata da árvore (pai antes dos filhos, irmãos ordenados por `order`).
   - `get_map_path(map_id)` retorna o caminho hierárquico formatado (ex.: `"World > Continente > Vila"`).
7. **Persistência e integração com `core.map_model`:**
   - `save_project(project, path)` grava `project.json` validado pelo schema (aceitando diretório do projeto ou caminho do arquivo `project.json`).
   - `load_project(path)` lê, valida contra `schemas/project.schema.json` e reconstrói a árvore exatamente equivalente.
   - Caminhos `file` fora de `maps/`, absolutos ou contendo `..` são rejeitados com `ValueError`.
   - Integração com `core.map_model.save_map` / `load_map` funciona sem duplicar lógica de serialização de mapa.
8. **Verificação completa:** `python scripts/verify_all.py` passa com código de saída `0`.
