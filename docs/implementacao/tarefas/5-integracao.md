# Onda 2: Integração e pacote portátil

Um agente, sozinho, depois de juntar as quatro frentes.

## Tarefa 5.1: Ligar as partes

- [ ] `app.py`: criar `Store`, `SecretVault`, `TerminalManager` e `WindowController` e entregá-los às pontes; `controller` recebe o `TerminalManager` como `sessions`.
- [ ] Botões "Exportar" e "Importar" nas configurações; após importar, recarregar o estado.
- [ ] Mostrar `dataRecovered` quando `load` indicar recuperação.
- [ ] Conferir que o bloqueio de navegação e a recusa de administrador (onda 0) continuam ativos depois das junções.
- [ ] Commit: `feat: wire the application together`

## Tarefa 5.2: Teste de ponta a ponta

- [ ] Um teste que: cria projeto em pasta temporária; cria comando `python -m http.server <porta> --bind 127.0.0.1` com essa porta; envia uma requisição com o servidor parado; usa "rodar e reenviar"; recebe `200`; sai; confere que a porta foi liberada.
- [ ] `uv run pytest` inteiro passa.
- [ ] Conferir item por item a seção "No app" de `../seguranca.md`.
- [ ] Conferir à mão contra a spec, item por item, e registrar o resultado em `docs/implementacao/verificacao.md`.
- [ ] Commit: `test: end-to-end flow`

## Tarefa 5.3: Pacote portátil

**Cria:** `bottega.spec`, `bottega/ui/logo.ico`, `scripts/build.ps1`

- [ ] `logo.ico` (16 a 256 px) gerado a partir de `prototipo/logo-4k.png`.
- [ ] PyInstaller em modo pasta, com saída em `dist/`, incluindo `bottega/ui/`, QtWebEngine e as DLLs do `pywinpty`. `PYINSTALLER_CONFIG_DIR` em `.cache/pyinstaller`.
- [ ] `scripts/build.ps1` gera `dist/Bottega/` e `dist/Bottega.zip`. Sem instalador, atalhos ou registro.
- [ ] Verificação: abrir o executável gerado com `BOTTEGA_DATA_DIR` temporário, rodar um comando nos três terminais e fechar. Registrar o tamanho do `.zip`.
- [ ] Commit: `build: portable windows package`
