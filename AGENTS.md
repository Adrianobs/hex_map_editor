# AGENTS.md — Regras de Desenvolvimento do `hex_map_editor`

## 1. Preparação Automática do Ambiente (Windows 11)
Antes de executar testes, linters ou o editor, verifique se o ambiente virtual `.venv` existe na raiz do repositório. Caso não exista, crie-o e instale as dependências:

```powershell
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
```

Use sempre o interpretador do ambiente virtual (`.venv\Scripts\python.exe`) para comandos do projeto.

## 2. Fluxo Obrigatório por Mudança (SDD)
Toda mudança deve seguir estritamente o ciclo:

1. **Planejador** (`agents/planejador.yaml`) — analisa `docs/BACKLOG.md` e `specs/capacidades/`, e cria `changes/<id>-<slug>/` com proposta, critérios de aceite e plano de testes em lote. Não altera código de produção.
2. **Implementador em lote** (`agents/implementador.yaml`) — implementa a mudança aprovada em `core/`, `editor/` e `tests/`, respeitando as fronteiras arquiteturais e rodando `python scripts/verify_all.py` até passar.
3. **Auditor em chat limpo** (`agents/auditor.yaml`) — revisa `git diff`, conformidade com `AGENTS.md`, `docs/ARCHITECTURE.md` e `schemas/map.schema.json`, e verifica cobertura real com `pytest-qt`.

Nenhuma mudança de código deve começar sem sua pasta de spec/plano em `changes/<id>-<slug>/`.
Nenhuma mudança é encerrada sem `python scripts/verify_all.py` passando com código de saída `0`.

## 3. Fronteiras Arquiteturais
- `core/` contém apenas lógica pura de domínio (geometria hexagonal, modelo de mapa, tileset, autotile, undo/redo, validação de schema).
- `core/` **NUNCA** pode importar `PySide6`, `PyQt*` ou `editor`.
- `editor/` contém a interface gráfica em `PySide6` e consome `core/`.
- A verificação automatizada dessas fronteiras é feita por `scripts/check_architecture.py`.

## 4. Regras de Testes
- Testes unitários ficam em `tests/unit/`.
- Testes de interface ficam em `tests/ui/` usando `pytest-qt` abrindo `EditorMainWindow()` real.
- É **proibido** mockar o alvo do teste ou chamar métodos `_privados` para pular interação real da UI.
- O smoke test deve garantir que `python -m editor` sobe sem erro e fecha limpo.

## 5. Fora de Escopo
- Sem `runtime/`, sem `pygame-ce`, sem colisão, sem eventos e sem variáveis de jogo.
