# Onda 1: Dados

Persistência, segredos, projetos e barra lateral.

## Tarefa 2.1: Armazenamento seguro contra falhas

**Arquivos:** `bottega/core/store.py`, `tests/test_store.py`
**Produz:**
```python
def empty_data() -> dict
class Store:
    def __init__(self, data_dir: Path, secrets: SecretVault | None = None): ...
    def load(self) -> tuple[dict, bool]     # (dados, recuperado)
    def save(self, data: dict) -> None
    def export(self, path: Path) -> None
    def import_(self, path: Path) -> dict   # ValueError se inválido
```
Gravação em arquivo temporário + `os.replace`; a versão anterior vira `data.json.bak`. Arquivo ilegível é renomeado para `data.json.corrupt-<timestamp>` e o backup é carregado.

- [ ] Testes:
```python
def test_first_load_is_empty(tmp_path):
    assert Store(tmp_path).load() == (empty_data(), False)

def test_round_trip(tmp_path): ...   # save(d) e load() devolvem d

def test_corrupt_file_is_kept_and_backup_restored(tmp_path):
    s = Store(tmp_path); s.save(first); s.save(second)
    (tmp_path / "data.json").write_text('{"proj')
    data, recovered = s.load()
    assert recovered and data == first
    assert list(tmp_path.glob("data.json.corrupt-*"))

def test_invalid_import_changes_nothing(tmp_path):
    with pytest.raises(ValueError):
        s.import_(bad_file)
    assert s.load()[0] == before
```

`import_` guarda uma cópia do arquivo atual em `data.json.before-import` antes de substituir:
```python
def test_import_keeps_a_copy_of_previous_data(tmp_path):
    s.save(before); s.import_(good_file)
    assert json.loads((tmp_path / "data.json.before-import").read_text()) == before
```
- [ ] Ver falhar; implementar; ver passar; commit: `feat: crash-safe data store`

## Tarefa 2.2: Segredos fora do arquivo

**Arquivos:** `core/secrets.py`, `tests/test_secrets.py`
**Produz:**
```python
SENSITIVE = r"^(cookie|.*(auth|password|credential|session|token|secret|api-?key).*|.*[-_]key)$"   # sem diferenciar maiúsculas
class SecretVault:                      # SecretVault(data_dir); arquivo secrets.dat cifrado com DPAPI (CryptProtectData via ctypes), chave f"{request_id}:{header.lower()}"
    def strip(self, data: dict) -> dict      # guarda os valores e põe "{{secret}}" no lugar
    def restore(self, data: dict) -> dict    # devolve os valores; ausente vira ""
```
`Store.save` remove de `secrets.dat` as entradas de requisições ou cabeçalhos que deixaram de existir. O arquivo só pode ser lido pelo mesmo usuário do Windows; em outro computador os valores voltam vazios.

- [ ] Testes, em pasta temporária (inclua um que confirme que `abc123` não aparece em `secrets.dat`):
```python
def test_token_not_written_to_disk(tmp_path):
    store.save(data_with_header("Authorization: Bearer abc123"))
    assert "abc123" not in (tmp_path / "data.json").read_text()
    assert header_of(store.load()[0]) == "Authorization: Bearer abc123"

def test_export_has_no_secret(tmp_path):
    assert "abc123" not in exported.read_text()

def test_deleted_request_removes_secret(tmp_path): ...
```
- [ ] Ver falhar; implementar; ver passar; commit: `feat: keep secrets encrypted outside the data file`

## Tarefa 2.3: Ponte e barra lateral

**Arquivos:** `bridges/store.py`, `ui/js/sidebar.js`, `ui/css/sidebar.css`, `tests/test_sidebar.py`
**Consome:** `Store`, `state`, `save`, `el`, `t`, `openItem`, `runCommand`, `closeTab`.

- `exportData` e `importData` abrem o seletor de arquivo do Qt; importar pede confirmação (`confirmImport`) e não executa nada.
- Comportamento da barra lateral e dos diálogos igual ao protótipo (spec, seções 2.1 e 2.2). O campo de pasta do projeto ganha um botão que abre o seletor de pastas.

- [ ] Testes: criar projeto, comando e pasta pela interface, recarregar a página e conferir que persistiram; arrastar comando sobre comando cria pasta; excluir pasta mantém os itens; remover projeto fecha as abas dele.
```python
def test_folder_delete_keeps_items(page, js):
    assert js("state.data.projects[0].commands.length") == 2
    assert js("state.data.projects[0].commands.every(c => c.folder === null)") is True
```
- [ ] Ver falhar; implementar; ver passar; commit: `feat: projects, commands and folders`

## Pendência para a integração
Os botões "Exportar" e "Importar" ficam na tela de configurações, que pertence à frente Janela. Exponha `api.store.exportData/importData`; a integração liga os botões.
