# Plano de implementação do Bottega

> Decisão de 2026-12-22: tudo fica dentro da pasta do projeto. Sem Inno Setup, sem Gerenciador de Credenciais e sem `%APPDATA%`.

> **Para agentes:** use a skill `superpowers:subagent-driven-development` ou `superpowers:executing-plans`. Os passos usam caixas `- [ ]`.

**Objetivo:** transformar o protótipo aprovado num app de Windows instalável.

**Arquitetura:** janela sem moldura do PySide6 com um `QWebEngineView` que carrega `bottega/ui/`. O JavaScript cuida da tela e do estado; o Python cuida de processos, arquivos, rede e janela. Os dois conversam por `QWebChannel`, com um objeto por área.

**Stack:** Python 3.15, PySide6 6.12, pywinpty 3.1, httpx, pytest, pytest-qt, `@xterm/xterm` 6.0.0 e `@xterm/addon-fit` 0.11.0 (arquivos copiados para o repositório), PyInstaller. Gerenciador: `uv`.

**Spec:** `docs/superpowers/specs/2026-12-22-bottega-design.md`

## Restrições globais
- As regras de `seguranca.md` valem em todas as tarefas.
- Somente Windows 10/11.
- Idiomas `en` (padrão), `it`, `pt`. Todo texto visível passa por `t()`.
- Dados em `data/data.json`, ao lado do app (no desenvolvimento, na raiz do projeto). `data/` não entra no git.
- A variável de ambiente `BOTTEGA_DATA_DIR` troca essa pasta. Todo teste a usa; nenhum toca nos dados reais.
- A interface carrega só arquivos locais; texto vindo de fora entra com `textContent` ou `xterm.write`, nunca `innerHTML`.
- Uma instância por vez.

## Pontos de atenção
Falhas prováveis que a spec não descreve. Cada uma tem teste na tarefa indicada.

1. **Comando com aspas, `&`, `%`, acentos ou caminho com espaços** chega intacto aos três terminais. (Tarefa 1.1)
2. **Parar, fechar a aba ou sair** não deixa processo filho vivo segurando a porta. (1.2)
3. **Pasta do projeto ou terminal inexistente** gera mensagem clara, sem travar. (1.2)
4. **`data.json` corrompido ou pela metade** não é sobrescrito nem perdido. (2.1)
5. **Saída muito grande e rápida** não congela a janela. (1.3)

## Ondas e agentes

| Onda | Frente | Arquivo | Agentes |
|---|---|---|---|
| 0 | Fundação | `tarefas/0-fundacao.md` | 1, sozinho |
| 1 | Terminal | `tarefas/1-terminal.md` | 1 |
| 1 | Dados | `tarefas/2-dados.md` | 1 |
| 1 | Requisições | `tarefas/3-requisicoes.md` | 1 |
| 1 | Janela e sistema | `tarefas/4-janela.md` | 1 |
| 2 | Integração e pacote portátil | `tarefas/5-integracao.md` | 1, sozinho |

As quatro frentes da onda 1 rodam **em paralelo**, cada uma em seu próprio worktree dentro da pasta do projeto, em `.worktrees/` (`superpowers:using-git-worktrees`), a partir do commit final da onda 0.

### Instruções para o agente coordenador
1. Execute a onda 0 e confirme que `uv run pytest` passa e a janela abre. Sem isso, não siga.
2. Dispare um agente por frente da onda 1, entregando: `CLAUDE.md`, este arquivo, `contratos.md`, `seguranca.md`, a spec e o arquivo da frente.
3. Cada frente termina com testes passando, commits no seu branch e um relatório curto do que ficou pendente.
4. Revise cada branch antes de juntar. Junte nesta ordem: dados, terminal, requisições, janela. Rode os testes após cada junção.
5. Execute a onda 2.

### Posse dos arquivos
Um agente só edita o que é seu. Precisou mudar outra coisa ou um contrato: pare e reporte ao coordenador.

| Frente | Arquivos |
|---|---|
| Fundação | `pyproject.toml`, `bottega/__main__.py`, `bottega/app.py`, `ui/index.html`, `ui/css/app.css`, `ui/js/{api,mock,state,tabs,main,i18n}.js`, `tests/conftest.py` |
| Terminal | `core/terminal.py`, `bridges/terminal.py`, `ui/js/terminal.js`, `ui/css/terminal.css`, `ui/vendor/`, `tests/test_terminal*.py` |
| Dados | `core/{store,secrets}.py`, `bridges/store.py`, `ui/js/sidebar.js`, `ui/css/sidebar.css`, `tests/test_store*.py`, `tests/test_secrets.py`, `tests/test_sidebar.py` |
| Requisições | `core/{http,curl}.py`, `bridges/http.py`, `ui/js/requests.js`, `ui/css/requests.css`, `tests/test_http.py`, `tests/test_curl.py`, `tests/test_requests_ui.py` |
| Janela | `window.py`, `bridges/window.py`, `ui/js/settings.js`, `ui/css/settings.css`, `tests/test_window*.py`, `tests/test_settings_ui.py` |

Caminhos sem prefixo são relativos a `bottega/`, exceto `tests/` e `pyproject.toml`. Na onda 2, o agente de integração pode editar qualquer arquivo.
