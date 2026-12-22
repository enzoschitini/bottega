# Onda 1: Requisições de API

Spec, seção 2.4. Os testes usam um servidor local em thread; nenhum acessa a internet.

## Tarefa 3.1: cURL

**Arquivos:** `bottega/core/curl.py`, `tests/test_curl.py`
**Produz:** `to_curl(request: dict, base: str) -> str`; `from_curl(text: str) -> dict` (`method`, `url`, `headers`, `body`; `ValueError` se não for um curl).

Opções aceitas: `-X/--request`, `-H/--header`, `-d/--data/--data-raw/--data-binary`, `--url`. Aceitar quebras de linha com `\`, `^` e crase. Referência: `fromCurl` no protótipo.

- [ ] Testes:
```python
def test_parse_post():
    r = from_curl("curl -X POST 'http://localhost:8000/a' \\\n -H \"Content-Type: application/json\" -d '{\"n\":1}'")
    assert r == {"method": "POST", "url": "http://localhost:8000/a",
                 "headers": "Content-Type: application/json", "body": '{"n":1}'}

def test_data_implies_post():
    assert from_curl("curl http://x -d a=1")["method"] == "POST"

def test_round_trip_keeps_quotes_in_body(): ...   # corpo com aspas simples

def test_not_a_curl():
    with pytest.raises(ValueError):
        from_curl("rm -rf /")
```
- [ ] Ver falhar; implementar; ver passar; commit: `feat: curl import and export`

## Tarefa 3.2: Envio e espera de porta

**Arquivos:** `core/http.py`, `bridges/http.py`, `tests/test_http.py`
**Produz:**
```python
def send(request: dict, base: str, timeout: float = 30.0) -> dict
# sucesso: {"status", "ms", "size", "headers", "body"}   erro: {"error": str, "port": int | None}
def wait_port(port: int, timeout: float = 30.0) -> bool
```
`{{base}}` é substituído na URL. Porta só é preenchida quando o host é `localhost` ou `127.0.0.1` e a conexão é recusada. Corpo exibido limitado a 2 MB, com aviso de corte. Na ponte, tudo roda em `QThreadPool`.

- [ ] Testes:
```python
def test_status_body_and_base(server):
    r = send({"method": "GET", "url": "{{base}}/users", "headers": "", "body": ""}, server.url)
    assert r["status"] == 200 and "Dante" in r["body"]

def test_refused_local_port():
    assert send(req(f"http://127.0.0.1:{free_port}/"), "")["port"] == free_port

def test_invalid_url_returns_error():
    assert "error" in send(req("isto não é url"), "")

def test_wait_port_times_out():
    assert wait_port(free_port, timeout=0.3) is False
```
- [ ] Ver falhar; implementar; ver passar; commit: `feat: send API requests`

## Tarefa 3.3: Tela

**Arquivos:** `ui/js/requests.js`, `ui/css/requests.css`, `tests/test_requests_ui.py`
**Consome:** `registerView`, `api.http`, `findItem`, `save`, `runCommand`, `restartCommand`, `t`.

Tela igual ao protótipo. Quando a resposta trouxer `port` e um comando do projeto tiver essa porta, mostrar o botão `runResend`: executa o comando, chama `waitPort` e reenvia quando responder.

- [ ] Testes:
```python
def test_response_html_is_shown_as_text(page, js):
    # servidor responde "<img id=x src=y>"
    assert js("document.getElementById('x')") is None
    assert "<img id=x" in response_text(js)

def test_offers_to_run_the_server(page, js):
    # comando com port=P, nada ouvindo em P
    assert "runResend" button visible
```
- [ ] Ver falhar; implementar; ver passar; commit: `feat: request tabs`
