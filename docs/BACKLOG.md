# Backlog — `hex_map_editor`

Lista de mudanças pequenas e coesas, executadas via SDD (**Planejador → Implementador → Auditor**).

- [x] **`001` — Bootstrap do Repositório, Core/Editor mínimos e Pipeline de Verificação**: estrutura inicial, `EditorMainWindow()` vazia com toolbar e sidebar placeholder, `check_architecture.py`, `verify_all.py`, teste de smoke de `python -m editor`.
- [ ] **`002` — Geometria Hexagonal e Projeção Levemente Isométrica (`core/hex_math.py`)**: conversão `(q, r)` ↔ pixel `(x, y)` com fator `iso_y_scale` (`0.65`–`0.75`), hit-test pixel→hex, cálculo dos 6 vizinhos diretos e polígonos para desenho.
- [ ] **`003` — Modelo de Mapa, N Camadas e Persistência JSON (`core/map_model.py`)**: criação/leitura/gravação validada por `schemas/map.schema.json`, suporte dinâmico a N camadas (`visible`, `opacity`, `locked`, ordem).
- [ ] **`004` — Sistema de Tiles Fixos (PNG RGBA) e Autotiles de 6 Vizinhos (`core/tileset.py`, `core/autotile.py`)**: carregamento de PNG RGBA com transparência real, catálogo unificado (1 ícone representante por autotile + tiles fixos) e cálculo de bitmask de 6 vizinhos com recálculo local das bordas afetadas.
- [ ] **`005` — Canvas Hexagonal Interativo, Grade, Zoom e Pan (`editor/canvas.py`)**: renderização das N camadas com `iso_y_scale`, transparência real, grade ligável/desligável (`G`), zoom com roda do mouse e pan fluido.
- [ ] **`006` — Undo/Redo Stack e Ferramentas Básicas de Desenho (`B`, `E`, Conta-gotas)**: `UndoRedoStack` transacional, pincel com arraste contínuo (`B`), borracha recalculando bordas vizinhas (`E`) e conta-gotas integrados ao canvas via UI real.
- [ ] **`007` — Balde em Lote (*Flood Fill*) (`F`)**: preenchimento em lote na matriz (sem recalcular bitmask célula a célula durante o preenchimento), recálculo único das bordas afetadas e **uma única entrada** no `UndoRedoStack`.
- [ ] **`008` — Barra Lateral Esquerda Unificada (Paleta Unificada, Camadas e Minimapa)**: seções colapsáveis/redimensionáveis; paleta unificada (autotiles no topo, fixos abaixo), gerenciamento dinâmico de N camadas (adicionar, remover, reordenar, visibilidade, opacidade, trava) e minimapa clicável.
- [ ] **`009` — Seleção, Copiar e Colar Região**: seleção retangular/hexagonal de células na camada ativa, `Ctrl+C`/`Ctrl+V` com pré-visualização e aplicação em uma única operação no `UndoRedoStack`.
- [ ] **`010` — Exportação JSON/PNG e Polimento de Toolbar/Atalhos**: diálogo de exportação JSON (validado pelo schema) e PNG (com transparência ou fundo sólido), revisão final de ícones, tooltips e atalhos (`B`, `E`, `F`, `G`, `Ctrl+Z`, `Ctrl+Y`).
