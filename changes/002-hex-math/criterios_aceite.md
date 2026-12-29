# Critérios de Aceite — `002` Geometria Hexagonal (`core/hex_math.py`)

- [ ] **CA-01 — Módulo puro em `core/`:** `core/hex_math.py` existe e não importa `PySide6`, `PyQt*` nem `editor`. `scripts/check_architecture.py` passa sem erros.
- [ ] **CA-02 — Conversão axial → pixel:** `hex_to_pixel(q, r, hex_size, iso_y_scale, orientation)` retorna `(0.0, 0.0)` para `(0, 0)` e aplica `iso_y_scale` (padrão `0.70`) exclusivamente no eixo Y, funcionando para `pointy_top` e `flat_top`.
- [ ] **CA-03 — Round-trip axial ↔ pixel:** Para qualquer célula inteira `(q, r)` em uma grade representativa (incluindo coordenadas negativas), `pixel_to_hex(*hex_to_pixel(q, r, ...), ...) == (q, r)` tanto para `pointy_top` quanto para `flat_top`, e para diferentes valores de `iso_y_scale` (`0.65`, `0.70`, `0.75`, `1.0`).
- [ ] **CA-04 — Hit-test com offset do centro:** Pontos levemente deslocados do centro de um hexágono `(q, r)` (ex.: dentro do raio interno) continuam mapeando para `(q, r)` via `pixel_to_hex` considerando `iso_y_scale`.
- [ ] **CA-05 — Arredondamento cúbico:** `cube_round` mantém a invariante cúbica (`q + r + s == 0`) em casos de borda/empate entre hexágonos adjacentes.
- [ ] **CA-06 — 6 vizinhos determinísticos:** `hex_neighbors(q, r)` retorna exatamente 6 coordenadas distintas em ordem fixa correspondente a `HEX_DIRECTIONS`, todas a distância hexagonal 1 de `(q, r)`.
- [ ] **CA-07 — 6 vértices do polígono:** `hex_corners(q, r, hex_size, iso_y_scale, orientation)` retorna exatamente 6 pontos `(x, y)` com `iso_y_scale` aplicado, centrados em `hex_to_pixel(q, r, ...)` e formando geometria coerente para `pointy_top` e `flat_top`.
- [ ] **CA-08 — Validação de parâmetros:** Valores inválidos (`hex_size <= 0`, `iso_y_scale <= 0`, `iso_y_scale > 1.0` ou `orientation` desconhecida) levantam `ValueError`.
- [ ] **CA-09 — Pipeline verde:** `python scripts/verify_all.py` (usando `.venv\Scripts\python.exe`) conclui com código de saída `0`.
