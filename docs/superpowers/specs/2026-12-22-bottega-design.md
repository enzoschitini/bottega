# Bottega: definição do produto

Data: 22/12/2026
Referência visual e de comportamento: `prototipo/bottega-v1.html` (aprovado).
Logo: `prototipo/logo.svg` e `prototipo/logo-4k.png`.

Itens marcados com **(proposta)** foram decididos na redação e podem ser alterados. Onde este documento e o protótipo divergirem, vale o documento.

## 1. Problema e objetivo

Os comandos usados com frequência em cada projeto ficam decorados, digitados de novo ou comentados no fim de algum arquivo. O Bottega é um app de Windows, instalável e independente do editor, que guarda esses comandos por projeto, executa cada um num terminal de verdade e reúne também as chamadas de API do projeto.

**Sucesso:** abrir o Bottega e subir um projeto sem precisar lembrar nem procurar um comando.

**Fracasso, mesmo que funcione tecnicamente:** um terminal que se comporta mal (cores, cursor, programas de tela cheia), um comando que roda sem a pessoa pedir ou comandos salvos que se perdem.

## 2. Escopo da primeira versão

### 2.1 Projetos e organização
- Projeto = nome + pasta no computador. Pode ser criado, editado e removido. Remover apaga apenas os dados no Bottega, com confirmação.
- Cada projeto tem duas seções: **Comandos** e **Requisições**.
- Pastas de um nível dentro de cada seção. Arrastar um item sobre outro cria uma pasta; sobre uma pasta, guarda; sobre o título da seção, retira. Pastas podem ser criadas vazias, renomeadas e excluídas. Excluir uma pasta mantém os itens.
- Não há arraste entre projetos nem entre seções.

### 2.2 Comandos
- Campos: nome, comando, subpasta (opcional), porta (opcional), projeto, terminal (PowerShell, CMD ou Git Bash) e fixar nos favoritos.
- **Clicar** abre a sessão com o comando no prompt, sem executar. **Enter** executa. **▶** abre e executa.
- O texto pode ser alterado no prompt antes do Enter. A alteração vale só para aquela execução.
- Parar encerra o processo e seus filhos. Reiniciar encerra, limpa a saída e executa o comando salvo.
- Quando o processo termina, o prompt volta com o comando. Código de saída diferente de zero marca a sessão como falha.
- Excluir pede confirmação.

### 2.3 Sessões e terminal
- Cada comando tem no máximo uma sessão aberta, em aba. Sessões limpas podem ser abertas à vontade.
- Terminal interativo real: cores, cursor, redesenho, tela alternativa (`vim`, `less`), rolagem, seleção, copiar e colar.
- `Ctrl+C` copia se houver seleção; sem seleção, interrompe.
- Fechar a aba encerra o processo **(proposta)**.
- Sessões e saídas não são restauradas depois de sair do app.

### 2.4 Requisições de API
- Campos: nome, método (GET, POST, PUT, PATCH, DELETE), URL, cabeçalhos e corpo. Autenticação é feita por cabeçalho.
- Resposta: status, tempo, tamanho, corpo e cabeçalhos.
- `{{base}}`: um endereço por projeto, usado nas URLs.
- Colar um `curl` no campo da URL preenche a requisição (`-X`, `-H`, `-d`, `--data`, `--data-raw`, `--data-binary`, `--url`). Qualquer requisição pode ser copiada como `curl`.
- Se nada responder numa porta local que pertence a um comando do projeto, o app oferece executar o comando e reenviar. No app real, o reenvio acontece quando a porta passa a responder, com limite de 30 segundos **(proposta)**.
- Tempo limite de uma requisição: 30 segundos **(proposta)**.

### 2.5 Interface
- Visual inspirado no Safari: barra de endereço com o comando ou a URL atual, abas, barra de favoritos e barra lateral. Mantém os três botões no estilo do Mac, o que exige janela sem a moldura do Windows.
- O app não altera o ponteiro do mouse: vale o do Windows.
- Tema escuro e claro na aplicação inteira.
- Favoritos (somente comandos) na barra superior e na tela inicial.
- Busca de comandos e requisições (`Ctrl+K`).
- Atalhos: `Ctrl+T` terminal novo, `Ctrl+W` fecha a aba, `Ctrl+R` executa de novo (comando), reinicia o shell (terminal) ou reenvia (requisição), `Ctrl+B` barra lateral, `Ctrl+,` configurações, `Ctrl+Enter` enviar requisição. Os atalhos do app têm prioridade sobre o terminal **(proposta)**.

### 2.6 Configurações
| Opção | Valores | Padrão |
|---|---|---|
| Idioma | inglês, italiano, português | inglês |
| Tema | escuro, claro | escuro |
| Terminal padrão (novos comandos e sessões) | PowerShell, CMD, Git Bash | PowerShell |
| Tamanho do texto do terminal | 12, 13, 15, 17 | 13 |
| Ao fechar a janela | manter na bandeja, sair e encerrar tudo | manter na bandeja |

O botão amarelo sempre envia para a bandeja. O app traduz a própria interface, nunca o conteúdo do usuário nem a saída dos processos. Git Bash só aparece se estiver instalado **(proposta)**.

## 3. Dados e segurança
- Dados num arquivo JSON na pasta `data/` ao lado do app **(proposta)**, gravado de forma que uma queda no meio não o corrompa.
- Exportar e importar esse arquivo, para backup e troca de computador.
- Valores sensíveis (tokens em cabeçalhos) ficam cifrados (DPAPI) num arquivo próprio em `data/`, fora do arquivo exportado.
- Uma única instância do app por vez **(proposta)**.
- O app roda como usuário comum e recusa abrir como administrador **(proposta)**. Não inicia com o Windows nem altera configurações do sistema. Detalhes em `docs/implementacao/seguranca.md`.

Exportação, importação e cofre de credenciais não aparecem no protótipo; as telas deles serão definidas na respectiva etapa.

## 3a. Versão V10 (referência: `prototipo/bottega-v10.html`)
- Barra lateral com uma lista por projeto (comandos, requisições e pastas na ordem do usuário), menu de três pontos e terminais abertos.
- Subir e parar o projeto inteiro, com confirmação do que vai rodar.
- Detectar comandos nos arquivos do projeto e compartilhar pelo `bottega.json`.
- Aviso de porta ocupada, caderno de erros e relatório para IA com segredos mascarados.
- Tela inicial com mascote, processos e métricas. Abas agrupadas por projeto e fechar todas.

## 4. Fora da primeira versão
- Pastas dentro de pastas.
- Vários ambientes, coleções compartilhadas e testes automáticos de API.
- macOS e Linux.

## 5. Abordagens

Já definido: Python, `pywinpty` para o pseudo-terminal, app de Windows.

Para construir a tela foram consideradas:

| Abordagem | A favor | Contra |
|---|---|---|
| **A. PySide6 com widgets nativos + `pyte`** | Só Python; app mais leve | A tela aprovada é refeita do zero; o `pyte` não trata tela alternativa; desenho do terminal, seleção e rolagem ficam por nossa conta |
| **B. Janela PySide6 com QtWebEngine, reaproveitando o HTML + `xterm.js`** | Aproveita o protótipo quase inteiro; terminal maduro | Há JavaScript na interface; instalador bem maior |

**Escolhida: B**, por ser a de menor risco técnico. O plano original era A, "tudo em Python". Com a interface agora pronta em HTML e JavaScript, B evita refazê-la e elimina a parte mais arriscada, o terminal. O processamento (terminais, arquivos, requisições com `httpx`, bandeja) continua em Python.

O `pyte` deixa de ser necessário.

Cuidados que a abordagem B exige, já que a interface poderá mandar executar comandos:
- A janela carrega somente os arquivos do próprio app, sem páginas nem scripts da internet; o `xterm.js` vai incluído no pacote.
- Saída de terminal, respostas de API e nomes salvos são sempre exibidos como texto, nunca interpretados como HTML.
- Importar um arquivo de comandos não executa nada.

## 6. Ordem de construção
1. Terminal funcionando numa janela, com `pywinpty`.
2. Projetos, comandos, pastas, favoritos e persistência.
3. Configurações, idiomas, temas e bandeja.
4. Requisições de API.
5. Exportação, segredos cifrados e pacote portátil (PyInstaller).

## 7. A critério de quem constrói
Estrutura dos módulos, formato interno do JSON, forma de comunicação entre a interface e o Python e ferramentas de teste.
