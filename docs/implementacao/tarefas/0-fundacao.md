# Onda 0: Fundação

Um agente, sozinho. Tudo o que as frentes paralelas compartilham nasce aqui. Leia `../contratos.md`.

## Tarefa 0.1: Repositório e janela

**Cria:** `.gitignore`, `pyproject.toml`, `bottega/{__init__,__main__,app}.py`, `bottega/{core,bridges}/__init__.py`, `bottega/ui/index.html`, `tests/conftest.py`, `tests/test_smoke.py`
**Produz:** `bottega.app.create_view(data_dir: str) -> QWebEngineView`; fixtures `page` (view carregada, com `BOTTEGA_DATA_DIR` temporário) e `js(script) -> Any` (executa na página e espera o resultado, inclusive Promises).

- [ ] `git init`, `.gitignore` para `.venv/`, `.worktrees/`, `.cache/`, `.superpowers/`, `data/`, `__pycache__/`, `build/`, `dist/`. Primeiro commit com a documentação e o protótipo.
- [ ] Em `pyproject.toml`: `[tool.uv] cache-dir = ".cache/uv"`, `python-preference = "only-system"`; pytest com `cache_dir = ".cache/pytest"` e `--basetemp=.cache/tmp`.
- [ ] `bottega.paths.default_data_dir() -> Path`: `BOTTEGA_DATA_DIR` se definido; senão `data/` ao lado do executável quando empacotado, ou na raiz do projeto. O perfil do QtWebEngine é em memória ou dentro dessa pasta.
- [ ] `uv init` com todas as dependências do plano, para que ninguém mais edite `pyproject.toml`. Se alguma não instalar no Python 3.15, pare e reporte.
- [ ] Teste:
```python
def test_page_loads(js):
    assert js("document.title") == "Bottega"
```
- [ ] Rodar e ver falhar; implementar; rodar e ver passar.
- [ ] Commit: `chore: scaffold app with web view`
- [ ] `tests/conftest.py` ganha fixtures automáticas (`autouse`): `BOTTEGA_DATA_DIR` temporário, para nenhum teste tocar nos dados reais.
- [ ] Bloquear na página navegação, janelas novas e recursos que não sejam `file:`, `qrc:` ou `data:`, com teste:
```python
def test_remote_navigation_is_blocked(page, js):
    js("location.href = 'https://example.com'")
    assert page.url().scheme() == "file"
```
- [ ] `__main__.py`: se o processo estiver elevado (`IsUserAnAdmin`), mostrar um aviso em en, it e pt e sair sem abrir a janela, com teste que simula a elevação:
```python
def test_refuses_to_run_as_admin(monkeypatch):
    monkeypatch.setattr(main_module, "is_elevated", lambda: True)
    monkeypatch.setattr(main_module, "show_admin_warning", lambda: None)
    assert main_module.main() == 1
```
- [ ] Commit: `feat: lock down the web view and refuse elevation`

## Tarefa 0.2: Contratos e pontes provisórias

**Cria:** `bridges/{terminal,store,http,window}.py`, `ui/js/{api,mock}.js`
**Produz:** as quatro classes com todos os slots e sinais da tabela de contratos, com corpo mínimo; `app.py` registra os quatro no canal.

- [ ] Teste:
```python
def test_bridges_registered(js):
    assert js("Object.keys(api).sort()") == ["http", "store", "terminal", "windowApi"]
def test_store_load_returns_empty_data(js):
    assert js("api.store.load().then(r => r.data.projects)") == []
```
- [ ] Implementar; testes passam; commit: `feat: define bridge contracts`

## Tarefa 0.3: Dividir o protótipo

**Fonte:** `prototipo/bottega-v1.html`
**Cria:** `ui/css/app.css`, arquivos vazios `ui/css/{terminal,sidebar,requests,settings}.css`, `ui/js/{state,tabs,main,i18n,sidebar,terminal,requests,settings}.js`, `ui/logo.svg`, `tests/test_ui_base.py`

Regras da migração:
- Aparência idêntica, incluindo cursor próprio e temas.
- Remover os dados de exemplo, a saída simulada e o `localStorage`; usar `api`.
- Implementar `tabs.js` com um elemento por aba (ver contratos).
- `terminal.js` e `requests.js` registram vistas simples, que as frentes substituem.
- Favoritos, tela inicial, busca e atalhos funcionam já nesta tarefa. Os atalhos do app têm prioridade sobre o terminal.
- `i18n.js` recebe todos os textos do protótipo mais as chaves abaixo (en / it / pt):

| Chave | en | it | pt |
|---|---|---|---|
| `exportData` | Export data | Esporta dati | Exportar dados |
| `importData` | Import data | Importa dati | Importar dados |
| `confirmImport` | Replace all current data? | Sostituire tutti i dati attuali? | Substituir todos os dados atuais? |
| `cwd_missing` | Project folder not found. | Cartella del progetto non trovata. | Pasta do projeto não encontrada. |
| `shell_missing` | This terminal is not installed. | Questo terminale non è installato. | Este terminal não está instalado. |
| `start_failed` | Could not start the process. | Impossibile avviare il processo. | Não foi possível iniciar o processo. |
| `save_failed` | Could not save your data. | Impossibile salvare i dati. | Não foi possível salvar os dados. |
| `request_failed` | Request failed: {x} | Richiesta fallita: {x} | A requisição falhou: {x} |
| `dataRecovered` | The data file was damaged. A backup was restored. | Il file dei dati era danneggiato. È stato ripristinato un backup. | O arquivo de dados estava danificado. Um backup foi restaurado. |

- [ ] Testes:
```python
def test_starts_empty_in_english(js):
    assert js("state.data.projects.length") == 0
    assert js("document.documentElement.lang") == "en"

def test_click_opens_without_running(js):
    js("state.data.projects=[{id:'p',name:'P',path:'C:/',base:'',open:true,folders:[],requests:[],"
       "commands:[{id:'c',name:'N',cmd:'dir',shell:'CMD',sub:'',port:null,fav:true,folder:null}]}]; render()")
    js("openItem('c')")
    assert js("tabs[0].state") == "idle"

def test_names_are_text_not_html(js):
    js("state.data.projects=[{id:'p',name:'<img id=x src=y>',path:'',base:'',open:true,folders:[],commands:[],requests:[]}]; render()")
    assert js("document.getElementById('x')") is None
```
- [ ] Implementar; testes passam; comparar visualmente com o protótipo; commit: `feat: port prototype UI`
