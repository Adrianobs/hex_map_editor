# Proposta Técnica — `002` Geometria Hexagonal e Projeção Levemente Isométrica (`core/hex_math.py`)

## 1. Objetivo
Implementar o módulo puro de geometria hexagonal em `core/hex_math.py`, responsável pelas conversões matemáticas entre coordenadas axiais `(q, r)` e coordenadas de pixel `(x, y)` com achatamento vertical configurável (`iso_y_scale`), hit-test inverso com arredondamento cúbico (*cube rounding*), enumeração determinística dos 6 vizinhos diretos e geração dos 6 vértices de cada hexágono para renderização no canvas.

## 2. Escopo
- **Inclui:**
  - Novo módulo `core/hex_math.py` sem dependências de GUI (`PySide6`, `PyQt*`, `editor`).
  - Exportação opcional dos tipos/funções principais em `core/__init__.py` (se desejado pelo implementador).
  - Suporte às duas orientações previstas em `docs/ARCHITECTURE.md` e `schemas/map.schema.json`: `pointy_top` (padrão) e `flat_top`.
  - Suporte a `iso_y_scale` configurável (padrão `0.70`, faixa sugerida `0.65`–`0.75`, aceitando qualquer valor no domínio do schema `0 < iso_y_scale <= 1.0`).
  - Testes unitários em `tests/unit/test_hex_math.py`.
- **Não inclui:**
  - Alterações em `editor/` (canvas, zoom/pan de UI, pintura ou widgets).
  - Modelo de mapa (`003`), autotiles (`006`) ou renderização visual (`007`).

## 3. API Pública Sugerida (`core/hex_math.py`)

### Constantes e Tipos
- `DEFAULT_ISO_Y_SCALE: float = 0.70`
- `MIN_SUGGESTED_ISO_Y_SCALE: float = 0.65`
- `MAX_SUGGESTED_ISO_Y_SCALE: float = 0.75`
- `Orientation = Literal["pointy_top", "flat_top"]`
- `AxialCoord = tuple[int, int]`
- `PixelPoint = tuple[float, float]`
- `HEX_DIRECTIONS: tuple[AxialCoord, ...]` — tupla imutável de 6 vetores `(dq, dr)` em ordem determinística (ex.: sentido horário iniciando em Leste `(1, 0)`), compatível com o futuro bitmask `0..5` de `core/autotile.py` (`006`):
  - índice `0`: `(1, 0)`
  - índice `1`: `(1, -1)`
  - índice `2`: `(0, -1)`
  - índice `3`: `(-1, 0)`
  - índice `4`: `(-1, 1)`
  - índice `5`: `(0, 1)`

### Validações de Entrada
- `_validate_hex_size(hex_size: float) -> None`: lança `ValueError` se `hex_size <= 0`.
- `_validate_iso_y_scale(iso_y_scale: float) -> None`: lança `ValueError` se `not (0.0 < iso_y_scale <= 1.0)` (alinhado com `schemas/map.schema.json`).
- `_validate_orientation(orientation: str) -> None`: lança `ValueError` se `orientation` não for `"pointy_top"` ou `"flat_top"`.

### Funções Principais
1. `hex_to_pixel(q: int, r: int, hex_size: float, iso_y_scale: float = 0.70, orientation: Orientation = "pointy_top") -> PixelPoint`
   - Para `pointy_top`:
     - `x = hex_size * (sqrt(3) * q + (sqrt(3) / 2) * r)`
     - `y = hex_size * (1.5 * r) * iso_y_scale`
   - Para `flat_top`:
     - `x = hex_size * (1.5 * q)`
     - `y = hex_size * ((sqrt(3) / 2) * q + sqrt(3) * r) * iso_y_scale`

2. `pixel_to_hex(x: float, y: float, hex_size: float, iso_y_scale: float = 0.70, orientation: Orientation = "pointy_top") -> AxialCoord`
   - Desfaz o achatamento vertical: `unscaled_y = y / iso_y_scale`.
   - Converte `(x, unscaled_y)` para coordenadas axiais fracionárias `(qf, rf)` conforme `orientation`:
     - `pointy_top`:
       - `qf = ((sqrt(3) / 3) * x - (1 / 3) * unscaled_y) / hex_size`
       - `rf = ((2 / 3) * unscaled_y) / hex_size`
     - `flat_top`:
       - `qf = ((2 / 3) * x) / hex_size`
       - `rf = ((-1 / 3) * x + (sqrt(3) / 3) * unscaled_y) / hex_size`
   - Aplica `cube_round(qf, rf)` para retornar o hexágono inteiro `(q, r)` mais próximo.

3. `cube_round(q: float, r: float) -> AxialCoord`
   - Calcula `s = -q - r`.
   - Arredonda `rq, rr, rs` com `round()`.
   - Corrige o componente com maior diferença absoluta (`|rq - q|`, `|rr - r|`, `|rs - s|`) para preservar `rq + rr + rs == 0`.
   - Retorna `(int(rq), int(rr))`.

4. `hex_neighbors(q: int, r: int) -> tuple[AxialCoord, ...]`
   - Retorna os 6 vizinhos diretos `(q + dq, r + dr)` seguindo exatamente a ordem determinística de `HEX_DIRECTIONS` (bits `0..5`).

5. `hex_corners(q: int, r: int, hex_size: float, iso_y_scale: float = 0.70, orientation: Orientation = "pointy_top") -> tuple[PixelPoint, ...]`
   - Calcula o centro `(cx, cy) = hex_to_pixel(q, r, hex_size, iso_y_scale, orientation)`.
   - Gera os 6 vértices `i = 0..5`:
     - `angle_deg = 60 * i - 30` para `pointy_top`
     - `angle_deg = 60 * i` para `flat_top`
     - `vx = cx + hex_size * cos(rad)`
     - `vy = cy + hex_size * sin(rad) * iso_y_scale`
   - Retorna uma tupla imutável com 6 pontos `(vx, vy)`.

## 4. Conformidade Arquitetural
- `core/hex_math.py` usa apenas biblioteca padrão do Python (`math`, `typing`).
- Respeita `scripts/check_architecture.py` (zero imports de `PySide6`, `PyQt*` ou `editor`).
- Mantém compatibilidade direta com `schemas/map.schema.json` (`hex_size > 0`, `0 < iso_y_scale <= 1.0`, `orientation in {"pointy_top", "flat_top"}`).
