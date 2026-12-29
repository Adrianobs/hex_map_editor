# Plano de Testes — `014` Gerador de Tiles e Autotiles Multi-Tema

## 1. Testes Unitários (`tests/unit/test_asset_generator.py`)
Sem GUI, sem mocks do alvo e sem acesso a diretórios fora de `tmp_path`:

1. **Presets de temas:**
   - Verifica que todos os 6 temas obrigatórios (`medieval`, `contemporaneo`, `baixa_fantasia`, `alta_fantasia`, `futurista`, `steampunk`) estão registrados e retornam configurações válidas.
2. **Geração de tiles fixos (spritesheet vertical):**
   - Testa para `externo` e `interno` que `generate_asset_image()` retorna `PIL.Image.Image` em modo `RGBA` com tamanho exato `(cols * tile_width, rows * tile_height)` e transparência real (`min_alpha == 0` e `max_alpha > 0`).
   - Verifica compatibilidade com `core.asset_catalog.slice_spritesheet()`.
3. **Geração de autotiles de 6 vizinhos:**
   - Testa geração `autotile` em `externo` e `interno` com modo `RGBA`, transparência real e 64 células (`8 × 8` máscaras compatíveis com `0..63` de `core/autotile.py`).
   - Verifica compatibilidade com `core.asset_catalog.slice_spritesheet()`.
4. **Determinismo por `seed`:**
   - Mesma configuração + mesmo `seed` → `img1.tobytes() == img2.tobytes()`.
   - Seeds distintos → conteúdo gerado diferente (para tile ou autotile).
5. **Sanitização e segurança de caminho:**
   - `sanitize_asset_filename("../evil/test")`, `"a\\b\\c"`, espaços e ausência de extensão `.png`.
   - `resolve_output_path()` sempre resolve dentro de `assets/tiles/` ou `assets/autotiles/`.
   - Sobrescrita acidental: com `allow_overwrite=False`, segunda tentativa no mesmo nome não sobrescreve o arquivo original (gera erro explícito ou sufixo seguro conforme contrato).
6. **Persistência e catálogo:**
   - `generate_and_save_asset()` grava arquivo PNG real em `tmp_path/assets/tiles/` ou `tmp_path/assets/autotiles/` e `scan_asset_catalog(tmp_path)` descobre o asset gerado.

## 2. Testes de Interface (`tests/ui/test_asset_generator_dialog.py`)
Usando `pytest-qt` abrindo `EditorMainWindow()` real, **sem** mocks do alvo e **sem** chamar métodos `_privados`:

1. **Abertura pelo menu/toolbar:**
   - Localiza a ação de abrir o gerador na janela principal e verifica que o diálogo é criado com todos os controles esperados (tipo, ambiente, 6 temas, nome, tamanho do tile, colunas/linhas, seed, pré-visualizar, gerar e salvar).
2. **Pré-visualização antes de salvar:**
   - Altera controles (tema, ambiente, tipo, seed) e clica no botão **Pré-visualizar** via `qtbot.mouseClick`.
   - Verifica que o preview exibe imagem RGBA válida sem criar arquivo em disco.
3. **Gerar e salvar + atualização da paleta:**
   - Define `tmp_path` como diretório de assets do editor (ou projeto temporário), preenche nome do arquivo e clica em **Gerar e Salvar** via `qtbot.mouseClick`.
   - Confirma que o arquivo PNG foi criado em `assets/tiles/` (para tile) ou `assets/autotiles/` (para autotile) e que a aba correspondente da paleta exibe o novo item em ordem alfabética.

## 3. Verificação Final em Lote
Executar com o interpretador do ambiente virtual:
```powershell
.venv\Scripts\python.exe scripts\verify_all.py
```
Critério: código de saída `0` (arquitetura, lint/check, testes unitários e testes de UI/smoke).
