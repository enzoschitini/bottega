# Contratos

Criados na onda 0. As frentes paralelas dependem deles.

## 1. Dados (`data.json`)

```json
{
  "version": 1,
  "settings": {"lang": "en", "theme": "dark", "shell": "PowerShell", "size": "13", "onClose": "quit", "controls": "mac", "radius": "12", "cpu": "on", "mem": "on", "gpu": "on", "awake": "on", "agentMode": "manual", "agentModel": "default", "agentEffort": "default", "agentSound": "chime", "agentVolume": "60", "agentNotify": "on", "agentMarkdown": "off"},
  "projects": [{
    "id": "hex", "name": "", "path": "", "base": "http://127.0.0.1:8000", "open": true,
    "folders":  [{"id": "hex", "kind": "commands | requests", "name": "", "open": true}],
    "commands": [{"id": "hex", "name": "", "cmd": "", "shell": "PowerShell", "sub": "", "port": null, "fav": false, "boot": false, "folder": null}],
    "requests": [{"id": "hex", "name": "", "method": "GET", "url": "{{base}}/", "headers": "", "body": "", "folder": null}]
  }]
}
```
- `shell`: `"PowerShell"`, `"CMD"` ou `"Git Bash"`. `onClose`: `"tray"` ou `"quit"` (padrão; dados sem `controls` são migrados uma vez para `"quit"`). `controls`: `"mac"` ou `"windows"` (botões da janela). `radius`: `"0"`, `"8"`, `"12"`, `"18"` ou `"24"` (cantos, em px). `cpu`, `mem`, `gpu`, `awake`: `"on"` ou `"off"` (itens da barra de status).
- Comandos e requisições aceitam `desc` (texto opcional). Um comando com `terminal: true` e `cmd` vazio é um terminal do projeto: abre um shell interativo na pasta.
- `id`: `crypto.randomUUID()` sem hífens.
- `headers`: uma linha `Nome: valor` por cabeçalho.
- Os dados de exemplo do protótipo **não** vão para o app; ele começa vazio.
- Campos acrescentados na V10, todos opcionais (a `version` continua 1): `pos` (número, ordem entre irmãos) em pastas, comandos e requisições; `boot` nos comandos (sobe com o projeto); `errors` e `dash` no projeto (caderno de erros e cartão aberto); `ui: {view, grouped}` e `metrics: {"AAAA-MM-DD": {runs, fails}}` na raiz (7 dias).
- Uma pasta guarda comandos e requisições; `kind` é opcional e só existe em dados antigos.
- O caderno de erros só guarda texto já mascarado. `errors` e `metrics` não vão na exportação.
- `agents` na raiz: os chats sem histórico (`id`, `project`, `title`, `mode`, `model`, `effort`, `fav`); vão na exportação.

### Segredos (`secrets.dat`)
- Valores de cabeçalhos sensíveis saem do `data.json` e ficam em `data/secrets.dat`, cifrados com DPAPI (via `ctypes`, sem `keyring`).
- A chave de cada valor é `[id da requisição, origem, cabeçalho, ocorrência]`. A origem é `esquema://host:porta`; um endereço sem esquema conta como origem própria. Assim, uma requisição importada que reaproveite o id e aponte para outro endereço não recebe o valor guardado.

## 2. Ponte Python ↔ JavaScript

Cada classe é um `QObject` em `bottega/bridges/`, registrado no `QWebChannel` com o nome indicado. Argumentos e retornos compostos trafegam como string JSON; `api.js` converte e devolve Promises.

| Nome no canal | Classe | Slots | Sinais |
|---|---|---|---|
| `terminal` | `TerminalBridge(manager)` | `start(sid, shell, cwd, command, cols, rows) -> str`; `write(sid, data)`; `resize(sid, cols, rows)`; `kill(sid)`; `shells() -> str` (lista JSON); `portHolder(port) -> str` (`{pid, name, sid}` ou `""`); `stats() -> str` (`{sid: {cpu, mem}}`) | `output(str sid, str data)`; `exited(str sid, int code)` |
| `store` | `StoreBridge(store, parent_window)` | `load() -> str` (`{"data":…, "recovered": bool, "lost": bool}`); `save(json) -> str`; `exportData() -> str`; `importData() -> str`; `pickFolder(current) -> str` | nenhum |
| `http` | `HttpBridge()` | `send(rid, json_request)`; `waitPort(rid, port, timeout_ms)`; `cancel(rid)`; `toCurl(json_request) -> str`; `fromCurl(text) -> str` | `response(str rid, str json)`; `portReady(str rid, bool ok)` |
| `project` | `ProjectBridge()` | `detect(path) -> str` (lista `{name, cmd, file}`); `readRepo(path) -> str` (`{commands, requests}` ou `""`); `writeRepo(path, text) -> str`; `openFolder(path) -> str` | nenhum |
| `system` | `SystemBridge()` | `stats() -> str` (`{cpu, mem, gpu}`, de 0 a 100 ou `null`); `keepAwake(on) -> bool` | nenhum |
| `agent` | `AgentBridge()` | `send(aid, text, images) -> str` (`images`: lista JSON de `data:` URLs); `load() -> str` e `save(json) -> str` (`data/agents.json`); `start(aid, cwd, session) -> str`; `files(folder, query) -> str` (lista JSON de caminhos para o `@`); `configure(aid, key, value) -> str` (`mode`, `model` ou `effort`); `answer(aid, request, allow) -> str`; `interrupt(aid) -> str`; `close(aid)` | `event(str aid, str json)` |
| `windowApi` | `WindowBridge(controller)` | `minimize()`; `close()`; `toggleMaximize()`; `startDrag()`; `startResize(edge)`; `applySettings(json)`; `quit()`; `flushed()`; `notify(title, body)` | nenhum |

A página define `window.setMaximized(bool)`; o `WindowController` a chama quando o estado muda e depois de `applySettings`, para tirar o arredondamento dos cantos com a janela maximizada.

Retorno `str` de `start` e `save`: `""` em caso de sucesso, ou um código de erro (`"cwd_missing"`, `"shell_missing"`, `"start_failed"`, `"save_failed"` e, só para CMD numa pasta de rede `\\servidor\pasta`, `"cwd_unc"`), que também é chave de tradução.

Em `HttpBridge`, `json_request` é a requisição mais o campo `base` do projeto; `fromCurl` devolve `""` se o texto não for um curl.

O JSON do sinal `response` é `{status, reason, ms, size, headers, body, binary, truncated}` quando houve resposta e `{error, port}` quando não houve (`port` é a porta local em que nada respondeu, ou `null`). `headers` é texto, uma linha por cabeçalho. `cancel(rid)` desiste de um `send` ou `waitPort`: nenhum sinal é emitido para ele. No Python, `send` e `wait_port` aceitam `cancelled: threading.Event | None`.

`recovered` indica que o backup substituiu um arquivo danificado; `lost`, que havia dados danificados e nada para restaurar (o arquivo fica guardado como `*.corrupt-*`).

`flushed()` é a resposta da página a `flushBeforeQuit()`, chamada pelo Python ao sair por Alt+F4 ou pela bandeja: grava o que estava pendente. A saída espera no máximo 1 s. Se a última gravação falhou (`StoreBridge.failed`), o app pergunta antes de sair; respondendo "não", continua aberto e a página segue tentando gravar.

`exportData` devolve `""`, `"cancelled"` ou `"save_failed"`; `importData` devolve `""`, `"cancelled"`, `"import_invalid"` ou `"save_failed"` (arquivo válido, mas o disco não gravou). `pickFolder` abre o seletor de pastas e devolve o caminho, ou `""` se cancelado (acrescentado na onda 0 para a tarefa 2.3).

Cada módulo de `bridges/` tem uma fábrica `create(context) -> QObject` (`context.data_dir`, `context.view`, `context.bridges`), chamada por `app.py` na ordem da tabela. `TerminalBridge` expõe `.manager` e `WindowBridge`, `.controller`.

`agent` executa o `claude` do `PATH` na pasta do projeto. Os retornos `str` são `""` ou `"agent_missing"`, `"cwd_missing"`, `"start_failed"`, `"agent_gone"`, `"image_invalid"` (também chaves de tradução). Os eventos estão descritos em `core/agent.py`.

`command` vazio em `start` abre um shell interativo. `command` preenchido executa e encerra.

No `bottega.json`, comandos, requisições e terminais aceitam `description`; um terminal é `{name, description?, terminal: true, shell, sub?}`. `readRepo` devolve `desc` e, nos terminais, `terminal: true` com `cmd` vazio.

## 3. Interfaces Python

```python
# core/terminal.py
SHELLS: tuple[str, ...] = ("PowerShell", "CMD", "Git Bash")
class TerminalError(Exception): code: str
class TerminalManager:
    def __init__(self, on_output: Callable[[str, str], None], on_exit: Callable[[str, int], None]): ...
    def start(self, sid: str, shell: str, cwd: str, command: str = "", cols: int = 80, rows: int = 24) -> None
    def write(self, sid: str, data: str) -> None
    def resize(self, sid: str, cols: int, rows: int) -> None
    def kill(self, sid: str) -> None
    def kill_all(self) -> None
    def running_count(self) -> int      # só processos iniciados com comando; sessões livres não contam
    def available_shells(self) -> list[str]
```
`on_output` e `on_exit` são chamados fora da thread da interface; a ponte os converte em sinais.

## 4. Interfaces JavaScript (globais)

```js
// state.js
state.data                      // conteúdo do data.json
save()                          // grava com atraso de 300 ms e chama render()
findItem(id)                    // {item, project, kind: "command"|"request"} | null
cwdOf(project, command)         // pasta do projeto + subpasta
el(tag, props, ...children)

// tabs.js
tabs                            // [{id, kind: "command"|"session"|"terminal"|"request", state: "idle"|"run"|"done"|"fail"}]
openItem(id)                    // abre a aba sem executar
runCommand(id)                  // abre e executa
restartCommand(id)
stopTab(id)
closeTab(id)
newSession()
render()
registerView(kind, {create(tab) -> HTMLElement, update(tab, element), destroy(tab)})
```
Cada aba tem o seu elemento, criado uma vez por `create` e apenas mostrado ou escondido depois. `render()` nunca recria um terminal.

`terminal.js` registra `command` e `session` e define `startProcess(tab, command)` e `stopProcess(tab)`, usados por `tabs.js`. `requests.js` registra `request`. `sidebar.js` define `renderSidebar()`, `editCommand(id, projectId)` e `editProject(id)`. `settings.js` define `openSettings()` e `applySettings()`. `i18n.js` define `t(key, vars)`.

`mock.js` implementa os cinco objetos da ponte quando `window.qt` não existe, para que a interface abra num navegador comum. Dentro do app (`window.qt` existe), se o canal não puder ser aberto, a página mostra um erro; o mock nunca entra no lugar.

## 5. Como a interface é carregada

A interface é servida como `app://ui/index.html` por um esquema próprio (`bottega/web.py`), que só lê arquivos de `bottega/ui/` (`.html`, `.js`, `.css`, `.svg`). Não se usa `file:`. A CSP não permite `eval` nem origens externas, e o interceptador bloqueia tudo que não seja `app://ui` ou `data:`. O `qwebchannel.js` é uma cópia em `ui/vendor/qtwebchannel/` da que vem no PySide6 instalado (um teste confere).

Acrescentado na onda 0 (detalhes nos comentários de cada arquivo):
- Uma vista pode ter também `show`, `focus`, `submit`, `clear` e `status`; `tab.element` é o elemento da aba. `stopProcess` pode devolver uma Promise.
- `state.js`: `flushBeforeQuit`, `uid`, `allCommands`, `allRequests`, `resolveUrl`, `notify`, `actions` (botões `data-do`), `flushSave`, `loadState`, `state.shells`.
- `tabs.js`: `active`, `tabOf`, `currentTab`, `dot`, `row`, `playButton`. `settings.js`: `fillShells`.
- `i18n.js`: `addText({chave: [en, it, pt]})` para textos novos de uma frente.
- `applySettings()` emite o evento `settingschange` em `document`.

Acrescentado depois da V10: `statusbar.js` (sensores e tela ligada); a tela de configurações substitui o antigo diálogo, mas `#setDialog` continua oferecendo `open` e `close()`.

Acrescentado na V10: `ui.js` (menu, diálogo de ferramentas, ícones), `report.js` (`redact`, relatório, caderno de erros, métricas), `project.js` (subir projeto, detectar, `bottega.json`), `dashboard.js` (tela inicial). `tabs.js` ganhou `runInBackground(id)` e `refreshTab()`.
