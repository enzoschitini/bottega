<p align="center">
  <img src="bottega/ui/logo.svg" alt="Logo do Bottega" width="96">
</p>

<h1 align="center">Bottega</h1>

<p align="center">
  App de Windows que organiza e executa os comandos e as requisições de API de cada projeto.
</p>

Os comandos de cada projeto costumam ficar decorados, digitados de novo ou anotados no fim de algum arquivo. O Bottega os guarda por projeto, executa cada um num terminal de verdade e reúne no mesmo lugar as chamadas de API. É independente do editor.

[Website](https://enzoschitini.github.io/bottega)

## Baixar

[**Baixar o instalador para Windows**](https://drive.usercontent.google.com/download?id=19eXp1OhjmSWiKQ1Ta5ME0lvQXM9cee7L&export=download&confirm=t) (Windows 10 ou 11, 64 bits)

1. Abra o `Bottega-Setup.exe` com dois cliques e clique em **OK**. Não precisa ser administrador.
2. O Bottega abre e passa a aparecer na busca do Windows.

O programa não tem assinatura digital, por isso o Windows pode mostrar o aviso "O Windows protegeu o computador". Para continuar, clique em **Mais informações** e em **Executar assim mesmo**.

Atualização, desinstalação e a versão sem instalação estão no [guia de instalação](scripts/package/LEIA-ME.md).

## O que ele faz

**Projetos e comandos**
- Comandos separados por projeto, com pastas e favoritos.
- Um clique põe o comando no prompt, sem executar; **Enter** executa; **▶** abre e executa.
- Sobe e para o projeto inteiro, com confirmação do que vai rodar.
- Detecta comandos nos arquivos do projeto e os compartilha pelo `bottega.json`.

**Terminal**
- PowerShell, CMD ou Git Bash (se estiver instalado), em abas.
- Terminal interativo: cores, cursor, programas de tela cheia, seleção, copiar e colar.
- Aviso de porta ocupada, caderno de erros e relatório para IA com segredos mascarados.

**Requisições de API**
- GET, POST, PUT, PATCH e DELETE, com cabeçalhos e corpo.
- Um endereço base por projeto, usado nas URLs como `{{base}}`.
- Importa um `curl` colado no campo da URL e copia qualquer requisição como `curl`.

**Interface**
- Temas escuro e claro, em inglês, italiano e português.

## Atalhos

| Atalho | Ação |
|---|---|
| `Ctrl+K` | Buscar comandos e requisições |
| `Ctrl+T` | Novo terminal |
| `Ctrl+W` | Fechar a aba |
| `Ctrl+R` | Executar de novo, reiniciar o terminal ou reenviar a requisição |
| `Ctrl+B` | Mostrar ou ocultar a barra lateral |
| `Ctrl+,` | Configurações |
| `Ctrl+Enter` | Enviar a requisição |

## Seus dados

- Ficam no seu computador, na pasta `data` ao lado do app.
- Valores sensíveis, como tokens em cabeçalhos, são cifrados pelo Windows (DPAPI) num arquivo separado, fora do arquivo exportado.
- A exportação e a importação servem para backup e troca de computador.
- A interface não carrega nada da internet.

## Desenvolvimento

Tecnologias: Python, PySide6 com QtWebEngine, interface em HTML e JavaScript sem framework, `pywinpty` com `xterm.js` no terminal e `httpx` nas requisições.

É preciso ter Windows, [uv](https://docs.astral.sh/uv/) e Python 3.15 ou mais novo já instalado (o projeto está configurado para não baixar o Python).

Os três comandos do dia a dia:

| Comando | O que faz |
|---|---|
| `scripts\dev.bat` | Abre o app direto do código, sem gerar executável. Usa a pasta `data` do projeto, separada da do app instalado |
| `scripts\clean.bat` | Apaga os executáveis gerados dentro do projeto. Os dados salvos são mantidos |
| `scripts\build.bat` | Gera `dist\Bottega-Setup.exe` e `dist\Bottega.zip` |

Rodar os testes:

```powershell
uv run pytest
```

Para gerar o instalador e o zip em outra pasta, use `scripts\make-zip.bat`.

### Estrutura

| Pasta | Conteúdo |
|---|---|
| `bottega/core` | Terminal, requisições, armazenamento e segredos |
| `bottega/bridges` | Comunicação entre a interface e o Python |
| `bottega/ui` | Interface em HTML, CSS e JavaScript |
| `tests` | Testes |
| `scripts` | Empacotamento e instalador |
| `docs` | Definição do produto e guias de implementação |
| `prototipo` | Protótipos de aparência e comportamento |

## Licença

[MIT](LICENSE). As bibliotecas usadas mantêm as próprias licenças.
