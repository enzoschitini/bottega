# Verificação da primeira versão

Data: 22/12/2026. Windows 11, Python 3.15, PySide6 6.12.1.

Como ler a coluna "Como": **teste** = `uv run pytest`; **exe** = o executável gerado, aberto com `BOTTEGA_DATA_DIR` temporário e dirigido por script; **código** = conferido por leitura; **à mão** = ainda precisa de uma pessoa.

## Spec

| Item | Resultado | Como |
|---|---|---|
| 2.1 Criar, editar e remover projeto (com confirmação) | ok | teste |
| 2.1 Seções Comandos e Requisições, pastas de um nível | ok | teste |
| 2.1 Arrastar para criar pasta, guardar e retirar | ok com eventos sintéticos; **falta com o mouse** | teste, à mão |
| 2.2 Campos do comando | ok | teste |
| 2.2 Clicar abre sem executar; Enter executa; ▶ abre e executa | ok | teste |
| 2.2 Texto alterado no prompt vale só para aquela execução | ok | teste |
| 2.2 Parar encerra os filhos; reiniciar limpa e executa o salvo | ok | teste |
| 2.2 Fim do processo devolve o prompt; código diferente de zero marca falha | ok | teste |
| 2.2 Excluir pede confirmação | ok (o diálogo real **falta ver**) | teste, à mão |
| 2.3 Uma sessão por comando, sessões livres à vontade | ok | teste |
| 2.3 Terminal interativo, cores, tela alternativa (`vim`, `less`) | ok em script; **falta usar na janela** | teste, à mão |
| 2.3 `Ctrl+C` copia ou interrompe; colar | interromper ok; **área de transferência real falta** | teste, à mão |
| 2.3 Fechar a aba encerra; nada é restaurado | ok | teste |
| 2.4 Método, URL, cabeçalhos, corpo, resposta | ok | teste |
| 2.4 `{{base}}`, colar e copiar `curl` | ok | teste |
| 2.4 Rodar o servidor e reenviar, limite de 30 s | ok com o terminal real | teste, exe |
| 2.4 Tempo limite de 30 s na requisição | ok | teste, código |
| 2.5 Visual, barra de endereço, abas, favoritos, barra lateral | **falta comparar com o protótipo na tela** | à mão |
| 2.5 Três botões, janela sem moldura, arrastar e redimensionar | lógica ok; **falta na tela real** | teste, à mão |
| 2.5 Ponteiro do Windows (o cursor próprio saiu na V10), tema claro e escuro | CSS presente; tema ok; **falta ver** | código, teste, à mão |
| 2.5 Busca `Ctrl+K` e atalhos com prioridade sobre o terminal | ok | teste |
| 2.6 Idioma, tema, terminal padrão, tamanho, ao fechar | ok | teste |
| 2.6 Amarelo vai para a bandeja; Git Bash só se instalado | ok (ícone na bandeja **falta ver**) | teste, à mão |
| 3 `data/data.json`, gravação segura, backup | ok | teste, exe |
| 3 Exportar e importar | ok (os seletores de arquivo reais **faltam**) | teste, à mão |
| 3 Token fora do `data.json`, em `secrets.dat` (DPAPI) | ok | teste, exe |
| 3 Uma instância por vez | ok | teste, exe |
| 3 Recusa abrir como administrador | lógica ok; **nunca executado elevado** | teste |
| 6.5 Pacote portátil | ok | exe |

## Segurança, seção "No app"

| Item | Resultado |
|---|---|
| 1. Usuário comum; como administrador avisa e fecha | ok (`bottega/__main__.py`, com teste). O executável não pede elevação (`uac_admin=False`) |
| 2. Nada executa sozinho | ok. Abrir o app, importar e abrir aba de comando não executam. A sessão limpa abre um shell vazio, por clique |
| 3. Só arquivos do app; navegação, janelas e recursos remotos bloqueados | ok, **depois de uma correção**: o interceptador de requisições nunca era chamado (faltava uma referência Python); só a CSP bloqueava. Agora há teste que falha sem ele |
| 4. Parar encerra só o que o comando criou (Job Object) | ok |
| 5. Grava só em `data/` e nos arquivos escolhidos; perfil do QtWebEngine não grava fora | ok. No teste do executável, nada novo em `%LOCALAPPDATA%\Bottega` nem em `%APPDATA%\Bottega` |
| 6. Sem inicialização automática, serviço, `PATH` ou associação | ok |
| 7. Pasta e `.zip`, sem instalador | ok |

Os seletores de arquivo e de pasta são os do Windows, chamados por `ctypes` (`bottega/dialogs.py`) com a opção de não acrescentar aos recentes; o app não grava nada no registro (o `QFileDialog` do Qt gravava um histórico em `HKCU\Software\QtProject`, e não é mais usado).

Fora do controle do app: o próprio Windows ainda pode registrar as pastas usadas recentemente nesses seletores; os programas que os seus comandos chamam gravam o que sempre gravam.

## Cabeçalhos protegidos
Vão cifrados para `data/secrets.dat` os valores de: `Cookie`; qualquer cabeçalho cujo nome contenha `auth` (inclui `Authorization` e `Proxy-Authorization`), `password`, `credential`, `session`, `token`, `secret`, `apikey` ou `api-key`; e os terminados em `-key` ou `_key`. Maiúsculas não importam. Os demais ficam em texto puro no `data.json`. Um valor que passou a ser protegido sai do `data.json` na próxima gravação; a cópia anterior (`data.json.bak`) só na seguinte.

## Executável

`scripts/build.ps1` gera `dist/Bottega/` (cerca de 340 MB) e `dist/Bottega.zip` (139,2 MB). No executável, com a janela real:
- a interface carrega de `app://ui/index.html` pela ponte real, sem erros na página;
- um comando rodou em PowerShell, CMD e Git Bash;
- "rodar e reenviar" recebeu `200`;
- uma segunda instância na mesma pasta saiu sozinha;
- ao sair, o processo terminou com código 0 e a porta do servidor ficou livre;
- o Git Bash não escreveu nada na pasta `HOME` temporária.

O script recusa recompilar se existir `dist/Bottega/data`, para não apagar dados de uma cópia em uso.

## Para testar à mão
1. Arrastar a janela, redimensionar pelas bordas, maximizar e restaurar, Alt+F4.
2. Bandeja: ícone, dica com a contagem, "Abrir" e "Sair e encerrar tudo"; abrir o app de novo traz a janela.
3. Aparência nos temas escuro e claro, comparada com `prototipo/bottega-v1.html`; cursor próprio.
4. Terminal: digitar, `vim`, `git log`, copiar e colar.
5. Arrastar comandos com o mouse; escolher pasta; exportar e importar pelos diálogos.
6. O `.zip` extraído em outra máquina sem Python (SmartScreen pode avisar: o executável não é assinado).

## Conhecido e adiado
- O CMD não trabalha em pasta de rede (`\\servidor\pasta`): o app recusa e sugere PowerShell, Git Bash ou uma unidade mapeada.
- `-d @arquivo` de um `curl` envia o texto `@arquivo`; `-d` não acrescenta `Content-Type` sozinho.
- O `curl` copiado leva os cabeçalhos com o token, e usa aspas de bash (não cola no CMD).
- Cabeçalhos são cifrados; token na URL, no corpo ou no comando fica em texto puro.
- Ao desligar o Windows, uma mudança dos últimos 300 ms pode se perder.
