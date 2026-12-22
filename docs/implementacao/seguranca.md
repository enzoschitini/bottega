# Segurança

Vale para todos os agentes e para todas as tarefas. Em caso de conflito com outro documento do plano, este prevalece.

## Durante o desenvolvimento
1. Criar, alterar e apagar arquivos **somente dentro da pasta do projeto** e das pastas temporárias dos testes. Os worktrees dos agentes ficam dentro da pasta do projeto.
2. Não usar privilégio de administrador. Se algo pedir elevação, pare e pergunte.
3. Não alterar o Windows: registro, variáveis de ambiente, `PATH`, serviços, tarefas agendadas, inicialização, firewall, antivírus ou política de execução do PowerShell.
4. Dependências só no ambiente do projeto (`uv`). Nada é instalado globalmente.
4a. Caches e temporários ficam em `.cache/` dentro do projeto (`uv`, pytest, PyInstaller). O `uv` usa o Python já instalado e não baixa outro.
5. Encerrar somente processos que o próprio agente ou teste iniciou, pelo identificador. Nunca pelo nome.
6. Testes: dados em `BOTTEGA_DATA_DIR` temporário, segredos de teste em pasta temporária, servidores apenas em `127.0.0.1` e comandos que só leem ou escrevem na pasta temporária.
7. Antes de apagar uma pasta por script, conferir que o caminho resolvido está dentro do projeto ou da pasta temporária.

## No app
1. Roda como usuário comum. Aberto como administrador, avisa e fecha.
2. Nenhum comando é executado sozinho: nem ao abrir o app, nem ao importar um arquivo, nem ao abrir uma aba. Sempre há um clique em ▶ ou um Enter.
3. A interface só carrega arquivos do próprio app. Navegação, janelas novas e recursos remotos são bloqueados.
4. Parar um comando encerra apenas os processos que ele criou (Job Object do Windows).
5. O app grava somente na pasta `data/` ao lado dele (no desenvolvimento, `data/` na raiz do projeto) e nos arquivos que o usuário escolher ao exportar. A única exceção é o `bottega.json`, gravado na pasta de um projeto quando o usuário clica em salvar no repositório. Segredos ficam em `data/secrets.dat`, cifrados com DPAPI. O perfil do QtWebEngine não grava fora de `data/`.
6. Sem inicialização automática, serviço, alteração de `PATH` ou associação de arquivos.
7. Duas distribuições. O `.zip` portátil não grava nada no Windows: apagar a pasta remove o app; `Create shortcut.bat` é opcional. O `Bottega-Setup.exe` (decisão do usuário em 22/12/2026) instala só para o usuário atual, sem administrador, em `%LOCALAPPDATA%\Programs\Bottega`, cria um atalho no menu Iniciar e uma entrada em "Aplicativos instalados" (`HKCU`). O app em si não muda o Windows.
7a. `scripts\make-zip.bat` gera o `Bottega-Setup.exe` e o `Bottega.zip` na pasta que o usuário informar; agentes, só dentro do projeto. Nenhum dos dois leva a pasta `data`. Desinstalar apaga só os arquivos listados em `install.json` e mantém `data`.
7b. Agentes não executam o instalador nem o desinstalador de verdade: os testes usam pastas temporárias e um registro falso.
8. Porta ocupada: o app só encerra comandos que ele mesmo iniciou. De outros programas, mostra nome e PID e não toca.
9. Detectar comandos e ler o `bottega.json` apenas leem arquivos da pasta do projeto; o que entra é mostrado antes e nada é executado.
10. Caderno de erros, relatório para IA e `bottega.json` mascaram segredos. A máscara é por padrões e pode falhar: revisar antes de compartilhar.

## O que o isolamento não cobre
- Os comandos que o usuário salva rodam no Windows real, com as permissões dele. É a função do app. Um comando destrutivo continua destrutivo.
- Estas regras são instruções aos agentes, não uma barreira técnica. O usuário deve manter o pedido de permissões ligado.
- Para separação de fato durante o desenvolvimento, usar uma máquina virtual ou uma conta do Windows separada, sem administrador.
