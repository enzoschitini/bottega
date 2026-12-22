# Onda 1: Terminal

É a parte mais arriscada do app. Contratos: seções 2 a 4 de `../contratos.md`.

## Tarefa 1.1: Executar um comando

**Arquivos:** `bottega/core/terminal.py`, `tests/test_terminal.py`
**Produz:** `TerminalManager.start`, `available_shells`, `build_cmdline(shell: str, command: str) -> tuple[str, str | None]` (executável, argumentos).

Como montar cada terminal. Use `winpty.PTY` diretamente, pois `PtyProcess.spawn` escapa as aspas de um jeito que o `cmd.exe` não entende:

| Terminal | Executável | Argumentos com comando |
|---|---|---|
| PowerShell | `powershell.exe` | `-NoLogo -EncodedCommand <base64 UTF-16LE>` do texto `{command}\nif ($?) { exit 0 } elseif ($LASTEXITCODE) { exit $LASTEXITCODE } else { exit 1 }` |
| CMD | `cmd.exe` | `/d /s /c "{command}"` |
| Git Bash | `<pasta do Git>\bin\bash.exe`, localizado pelo registro ou em `Program Files`. **Não** usar o `bash` do `PATH`, que pode ser outro | `--login -c {command}` |

Sem comando: o mesmo executável, interativo.

- [ ] Testes (o helper `run(shell, command, cwd)` devolve `(saida, codigo)` com limite de 20 s):
```python
@pytest.mark.parametrize("shell", ["PowerShell", "CMD", "Git Bash"])
def test_runs_and_reports_exit_code(shell, tmp_path):
    out, code = run(shell, "echo ola", tmp_path)
    assert "ola" in out and code == 0
    assert run(shell, "exit 3", tmp_path)[1] == 3

@pytest.mark.parametrize("shell", ["PowerShell", "CMD", "Git Bash"])
def test_special_characters_survive(shell, tmp_path):
    folder = tmp_path / "pasta com espaço"; folder.mkdir()
    out, _ = run(shell, 'echo "a & b ção 100%"', folder)
    assert "a & b ção 100%" in out

def test_native_exit_code_in_powershell(tmp_path):
    assert run("PowerShell", "cmd /c exit 7", tmp_path)[1] == 7
```
- [ ] Ver falhar; implementar; ver passar; commit: `feat: run commands in a pseudo terminal`

## Tarefa 1.2: Entrada, redimensionamento, encerramento e erros

**Arquivos:** os mesmos.
**Produz:** `write`, `resize`, `kill`, `kill_all`, `running_count`.

`kill` encerra o processo e todos os filhos com um **Job Object** do Windows (`ctypes`): criar o job com `JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE`, associar o processo logo após o `spawn` e usar `TerminateJobObject`. `PtyProcess.terminate` sozinho deixa filhos vivos. Não use `taskkill` nem encerre por nome: o número de um processo que já saiu pode ser reaproveitado por outro programa. Se não for possível associar ao job, `start` encerra o processo e falha com `start_failed`.

- [ ] Testes:
```python
def test_kill_frees_the_port_of_a_child(tmp_path):
    # inicia `python -m http.server <porta livre> --bind 127.0.0.1` via CMD, espera a porta abrir,
    # chama manager.kill(sid)
    assert wait_until(lambda: not port_open(port), timeout=10)
    assert manager.running_count() == 0

def test_kill_leaves_other_processes_alone(tmp_path):
    # um processo iniciado pelo teste, fora do manager, continua vivo após kill e kill_all
    assert outsider.poll() is None

def test_interactive_session_accepts_input(tmp_path):
    # start sem comando; write("echo vivo\r")
    assert wait_until(lambda: "vivo" in output(), timeout=15)

def test_missing_folder(tmp_path):
    with pytest.raises(TerminalError) as e:
        manager.start("s", "CMD", str(tmp_path / "nao-existe"), "dir")
    assert e.value.code == "cwd_missing"

def test_missing_shell(monkeypatch, tmp_path):
    # Git Bash não encontrado
    assert error.code == "shell_missing"
    assert "Git Bash" not in manager.available_shells()
```
- [ ] Ver falhar; implementar; ver passar; commit: `feat: control and stop terminal processes`

## Tarefa 1.3: Ponte e tela

**Arquivos:** `bridges/terminal.py`, `ui/js/terminal.js`, `ui/css/terminal.css`, `ui/vendor/xterm/`, `tests/test_terminal_ui.py`
**Consome:** `registerView`, `api.terminal`, `findItem`, `cwdOf`, `t`.
**Produz:** `startProcess(tab, command)`, `stopProcess(tab)`.

- Baixar `@xterm/xterm` 6.0.0 e `@xterm/addon-fit` 0.11.0 do registro npm para `ui/vendor/xterm/`, com a licença.
- Aba de comando: saída no `xterm`; abaixo, enquanto não roda, a linha de prompt do protótipo com o comando salvo. Enter executa o texto da linha sem alterar o salvo.
- Aba de sessão: shell interativo direto no `xterm`.
- `Ctrl+C` com seleção copia; sem seleção vai para o processo.
- Tema e tamanho da fonte seguem as configurações, inclusive depois de abertas.
- A ponte agrupa a saída em lotes de no máximo 16 ms antes de emitir o sinal.

- [ ] Testes:
```python
def test_enter_runs_and_shows_output(page, js):
    # projeto com comando "echo ola" (CMD) em pasta temporária
    js("openItem('c')"); press_enter_in_prompt(js)
    assert wait_until(lambda: "ola" in js("terminalText('c')"))
    assert wait_until(lambda: js("tabs[0].state") == "done")

def test_flood_keeps_ui_responsive(page, js):
    # comando que imprime 100000 linhas
    assert wait_until(lambda: js("tabs[0].state") == "done", timeout=60)
    assert slowest_js_roundtrip < 1.0   # medido durante a execução
```
`terminalText(tabId)` devolve o texto do buffer do `xterm`.
- [ ] Ver falhar; implementar; ver passar; testar à mão `vim` ou `git log` (tela alternativa); commit: `feat: interactive terminal tabs`
