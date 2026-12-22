# Contratos

Criados na onda 0. As frentes paralelas dependem deles.

## 1. Dados (`data.json`)

```json
{
  "version": 1,
  "settings": {"lang": "en", "theme": "dark", "shell": "PowerShell", "size": "13", "onClose": "tray"},
  "projects": [{
    "id": "hex", "name": "", "path": "", "base": "http://127.0.0.1:8000", "open": true,
    "folders":  [{"id": "hex", "kind": "commands | requests", "name": "", "open": true}],
    "commands": [{"id": "hex", "name": "", "cmd": "", "shell": "PowerShell", "sub": "", "port": null, "fav": false, "folder": null}],
    "requests": [{"id": "hex", "name": "", "method": "GET", "url": "{{base}}/", "headers": "", "body": "", "folder": null}]
  }]
}
```
- `shell`: `"PowerShell"`, `"CMD"` ou `"Git Bash"`. `onClose`: `"tray"` ou `"quit"`.
- `id`: `crypto.randomUUID()` sem hífens.
- `headers`: uma linha `Nome: valor` por cabeçalho.
- Os dados de exemplo do protótipo **não** vão para o app; ele começa vazio.

## 2. Ponte Python ↔ JavaScript

Cada classe é um `QObject` em `bottega/bridges/`, registrado no `QWebChannel` com o nome indicado. Argumentos e retornos compostos trafegam como string JSON; `api.js` converte e devolve Promises.

| Nome no canal | Classe | Slots | Sinais |
|---|---|---|---|
| `terminal` | `TerminalBridge(manager)` | `start(sid, shell, cwd, command, cols, rows) -> str`; `write(sid, data)`; `resize(sid, cols, rows)`; `kill(sid)`; `shells() -> str` (lista JSON) | `output(str sid, str data)`; `exited(str sid, int code)` |
| `store` | `StoreBridge(store, parent_window)` | `load() -> str` (`{"data":…, "recovered": bool}`); `save(json) -> str`; `exportData() -> str`; `importData() -> str`; `pickFolder(current) -> str` | nenhum |
| `http` | `HttpBridge()` | `send(rid, json_request)`; `waitPort(rid, port, timeout_ms)`; `toCurl(json_request) -> str`; `fromCurl(text) -> str` | `response(str rid, str json)`; `portReady(str rid, bool ok)` |
| `windowApi` | `WindowBridge(controller)` | `minimize()`; `close()`; `toggleMaximize()`; `startDrag()`; `startResize(edge)`; `applySettings(json)`; `quit()` | nenhum |

Retorno `str` de `start` e `save`: `""` em caso de sucesso, ou um código de erro (`"cwd_missing"`, `"shell_missing"`, `"start_failed"`, `"save_failed"`), que também é chave de tradução.

Em `HttpBridge`, `json_request` é a requisição mais o campo `base` do projeto; `fromCurl` devolve `""` se o texto não for um curl.

`exportData` devolve `""`, `"cancelled"` ou `"save_failed"`; `importData` devolve `""`, `"cancelled"` ou `"import_invalid"`. `pickFolder` abre o seletor de pastas e devolve o caminho, ou `""` se cancelado (acrescentado na onda 0 para a tarefa 2.3).

Cada módulo de `bridges/` tem uma fábrica `create(context) -> QObject` (`context.data_dir`, `context.view`, `context.bridges`), chamada por `app.py` na ordem da tabela. `TerminalBridge` expõe `.manager`.

`command` vazio em `start` abre um shell interativo. `command` preenchido executa e encerra.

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
tabs                            // [{id, kind: "command"|"session"|"request", state: "idle"|"run"|"done"|"fail"}]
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

`mock.js` implementa os quatro objetos da ponte quando `window.qt` não existe, para que a interface abra num navegador comum.

Acrescentado na onda 0 (detalhes nos comentários de cada arquivo):
- Uma vista pode ter também `show`, `focus`, `submit`, `clear` e `status`; `tab.element` é o elemento da aba. `stopProcess` pode devolver uma Promise.
- `state.js`: `uid`, `allCommands`, `allRequests`, `resolveUrl`, `notify`, `actions` (botões `data-do`), `flushSave`, `loadState`, `state.shells`.
- `tabs.js`: `active`, `tabOf`, `currentTab`, `dot`, `row`, `playButton`. `settings.js`: `fillShells`.
- `i18n.js`: `addText({chave: [en, it, pt]})` para textos novos de uma frente.
- `applySettings()` emite o evento `settingschange` em `document`.
