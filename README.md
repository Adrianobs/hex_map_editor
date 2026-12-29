# hex_map_editor

Editor visual de mapas hexagonais levemente isométricos construído em **Python 3.12** e **PySide6**, seguindo **Spec-Driven Development (SDD)**.

## Escopo e Recursos
- Foco exclusivo em edição visual de mapas (sem `runtime/`, sem `pygame-ce`, sem colisão, sem eventos e sem variáveis).
- Projeção hexagonal levemente isométrica (`iso_y_scale` padrão `0.70`, faixa sugerida `0.65`–`0.75`).
- **4 camadas padrão** (`ground`, `ground_decor`, `objects`, `overhead`) dentro de um suporte dinâmico a **N camadas** (visibilidade, opacidade, trava e ordem de desenho).
- **Escala 3D e offset por elemento (estilo Inkarnate)** com âncora `bottom_center` e *Y-sorting* para objetos maiores que o tile.
- **Autotiles hexagonais** por bitmask de 6 vizinhos (chão, florestas e regiões montanhosas) + tiles fixos em PNG RGBA com transparência real.
- **Árvore de mapas estilo RPG Maker** (`project.json` + `maps/`) com suporte a aninhamento hierárquico.
- **Assets globais e tilesets de altura infinita** (`assets/autotiles/` e `assets/tiles/`) ordenados alfabeticamente e fatiados com largura fixa e altura vertical ilimitada.
- **Paleta em abas responsiva** (`Autotiles` / `Tiles`) com *flow layout* adaptável à largura da barra lateral e rolagem exclusivamente vertical.
- **Gerador integrado multi-tema** de tiles e autotiles (Medieval, Contemporâneo, Baixa Fantasia, Alta Fantasia, Futurista / Sci-Fi e Steampunk).
- Exportação para **JSON** e **PNG**.

## Preparação do ambiente (Windows 11)

```powershell
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
```

## Como executar

```powershell
.venv\Scripts\python -m editor
```

## Como verificar tudo

```powershell
.venv\Scripts\python scripts/verify_all.py
```

O pipeline executa em sequência:
1. `python scripts/check_architecture.py`
2. `ruff check .`
3. `pytest` (incluindo smoke test de `python -m editor`)
