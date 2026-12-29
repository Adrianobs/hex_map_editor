# Plano de Testes em Lote — `002` Geometria Hexagonal (`core/hex_math.py`)

## Estratégia
Todos os testes desta mudança são unitários puros em `tests/unit/test_hex_math.py`, executados sem GUI via `pytest` (e validados em conjunto por `.venv\Scripts\python.exe scripts/verify_all.py`).
- Sem mocks do alvo do teste.
- Sem chamadas a métodos `_privados`.
- Não há alteração em `editor/` nesta mudança; o smoke test de UI existente continua garantindo que `python -m editor` sobe e fecha limpo.

## Casos de Teste (`tests/unit/test_hex_math.py`)

1. **Origem e simetria básica (`hex_to_pixel`)**
   - `(0, 0)` mapeia para `(0.0, 0.0)` em `pointy_top` e `flat_top`.
   - Comparar `y` com `iso_y_scale=0.70` vs `iso_y_scale=1.0`: `y_iso == pytest.approx(y_1 * 0.70)` e `x_iso == pytest.approx(x_1)`.

2. **Round-trip axial ↔ pixel (`hex_to_pixel` + `pixel_to_hex`)**
   - Parametrizar `orientation` em `["pointy_top", "flat_top"]` e `iso_y_scale` em `[0.65, 0.70, 0.75, 1.0]`.
   - Verificar `pixel_to_hex(*hex_to_pixel(q, r, ...), ...) == (q, r)` para `q in range(-5, 6)` e `r in range(-5, 6)`.

3. **Hit-test próximo às bordas internas (`pixel_to_hex`)**
   - Para um centro `(cx, cy)` de `(q, r)`, deslocar em `(dx, dy * iso_y_scale)` dentro de 40% de `hex_size` em várias direções angulares e confirmar que retorna `(q, r)`.

4. **Arredondamento cúbico (`cube_round`)**
   - Testar valores fracionários que caem próximos ao centro e casos que disparam cada um dos 3 ramos de correção (`q_diff`, `r_diff`, `s_diff`).

5. **Vizinhos diretos (`hex_neighbors` e `HEX_DIRECTIONS`)**
   - Verificar que `HEX_DIRECTIONS` tem comprimento `6`, sem duplicatas e sem `(0, 0)`.
   - Verificar ordem determinística de `hex_neighbors(2, -1)` comparando com `[(2 + dq, -1 + dr) for dq, dr in HEX_DIRECTIONS]`.
   - Confirmar reciprocidade: se `b` está em `hex_neighbors(a)`, então `a` está em `hex_neighbors(b)`.

6. **Vértices do polígono (`hex_corners`)**
   - Verificar que retorna exatamente `6` pontos distintos para `pointy_top` e `flat_top`.
   - Verificar que a média das coordenadas `(x, y)` dos 6 vértices coincide com `hex_to_pixel(q, r, ...)`.
   - Verificar que o raio desescalonado `hypot(vx - cx, (vy - cy) / iso_y_scale)` é igual a `hex_size` para todos os 6 vértices.

7. **Validação de entradas inválidas**
   - `hex_size <= 0` → `ValueError`.
   - `iso_y_scale <= 0` ou `iso_y_scale > 1.0` → `ValueError`.
   - `orientation="diagonal"` → `ValueError`.

## Comando de Verificação
```powershell
.venv\Scripts\python.exe scripts/verify_all.py
```
