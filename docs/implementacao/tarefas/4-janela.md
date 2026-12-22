# Onda 1: Janela e sistema

## Tarefa 4.1: Janela sem moldura

**Arquivos:** `bottega/window.py`, `bridges/window.py`, `tests/test_window.py`
**Produz:**
```python
class Sessions(Protocol):
    def running_count(self) -> int
    def kill_all(self) -> None
class WindowController:
    def __init__(self, view: QWidget, sessions: Sessions): ...
    def minimize(self); def close(self); def toggle_maximize(self)
    def start_drag(self); def start_resize(self, edge: str)
    def apply_settings(self, settings: dict); def quit(self)
```
- Botão vermelho e Alt+F4 seguem `onClose`; o amarelo sempre vai para a bandeja; o verde maximiza e restaura.
- Arrastar pela barra superior com `startSystemMove`; redimensionar pelas bordas com `startSystemResize`. Duplo clique na barra maximiza.
- O tamanho e a posição da janela são lembrados com `QSettings` em formato INI, num arquivo dentro da pasta de dados (`window.ini`). O formato padrão gravaria no registro do Windows.
- Sem inicialização automática com o Windows.

- [ ] Testes, com `Sessions` falso:
```python
def test_close_to_tray_keeps_sessions(controller, sessions):
    controller.apply_settings({"onClose": "tray", "lang": "en"}); controller.close()
    assert sessions.killed is False and not view.isVisible()

def test_close_quit_kills_everything(controller, sessions):
    controller.apply_settings({"onClose": "quit", "lang": "en"}); controller.close()
    assert sessions.killed is True
```
- [ ] Ver falhar; implementar; ver passar; commit: `feat: frameless window`

## Tarefa 4.2: Bandeja e instância única

**Arquivos:** `window.py`, `tests/test_window_tray.py`
**Produz:** `single_instance(name: str = "Bottega-single") -> QLocalServer | None` (`None` se já houver uma instância, que é trazida à frente).

- Bandeja com o ícone da logo e menu "Abrir" e "Sair e encerrar tudo", no idioma escolhido; a dica mostra quantos comandos estão rodando.

- [ ] Testes:
```python
def test_second_instance_is_rejected(qtbot):
    first = single_instance("t"); assert first
    assert single_instance("t") is None

def test_tray_menu_follows_language(controller):
    controller.apply_settings({"onClose": "tray", "lang": "it"})
    assert [a.text() for a in controller.tray.contextMenu().actions()] == ["Apri", "Esci e ferma tutto"]
```
- [ ] Ver falhar; implementar; ver passar; commit: `feat: system tray and single instance`

## Tarefa 4.3: Tela de configurações

**Arquivos:** `ui/js/settings.js`, `ui/css/settings.css`, `tests/test_settings_ui.py`
**Consome:** `state.data.settings`, `save`, `api.windowApi`, `api.terminal.shells`, `t`.
**Produz:** `openSettings()`, `applySettings()`.

Igual ao protótipo (spec, 2.6). "Git Bash" só aparece se `shells()` o listar. `applySettings` também avisa o Python com `api.windowApi.applySettings`.

- [ ] Testes: trocar para `it` muda `document.documentElement.lang` para `"it"` e o título da tela para `"Impostazioni"`; a preferência persiste após recarregar.
- [ ] Ver falhar; implementar; ver passar; commit: `feat: settings screen`
