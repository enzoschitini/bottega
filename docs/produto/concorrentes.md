# Bottega e os concorrentes

Levantamento de 22/12/2026. Serve para posicionar o produto e escolher as próximas funções.

**Como ler:** as páginas de Solo, localhost, DevWebUI, DevCommandCenter e YouRun foram lidas. VS Code, Warp e Bruno vêm de resultados de busca e da documentação citada, sem teste prático. Nenhum produto foi instalado. "Não vi" significa que a fonte não menciona, e não que a função não exista.

## 1. Quem são

| Produto | O que é | Licença ou preço |
|---|---|---|
| [localhost](https://github.com/marcellosso/localhost) | Gerenciador de processos locais para Windows, macOS e Linux. O concorrente mais completo na parte de comandos. | MIT, grátis |
| [Solo](https://soloterm.com/) | Workspace de terminais e processos, hoje voltado a orquestrar agentes de IA. | Grátis até 4 projetos; plano pago |
| [DevWebUI](https://github.com/LunarWerxs/DevWebUI) | Painel de servidores locais com interface web e MCP. Sem versão pronta para Windows publicada. | PolyForm Noncommercial (não é open source) |
| [YouRun](https://github.com/gantrol/YouRun) | Comandos de vários projetos, com interface e CLI. Sem terminal interativo. | Apache 2.0 |
| [DevCommandCenter](https://github.com/MathiasPaulenko/dev-command-center) | Cartões de comandos com histórico de execuções. Python e PySide6. | MIT |
| [VS Code](https://code.visualstudio.com/docs/debugtest/tasks) | Tasks por projeto dentro do editor. | Grátis |
| [Warp](https://docs.warp.dev/) | Terminal com comandos salvos e IA integrada. | Grátis com plano pago |
| [Bruno](https://www.usebruno.com/) | Cliente de API que guarda coleções no repositório. | Open source |

## 2. O que cada um faz

| Função | Bottega | localhost | Solo | DevWebUI | YouRun |
|---|---|---|---|---|---|
| Comandos por projeto | Sim | Sim | Sim | Sim | Sim |
| Terminal interativo de verdade | Sim | Não vi | Sim | Não vi | Não |
| Clicar leva ao prompt sem executar | Sim | Não vi | Não vi | Não vi | Não vi |
| Cliente de requisições de API | **Sim** | Não vi | Não vi | Não vi | Não vi |
| Oferece subir o servidor e reenviar a requisição | **Sim** | Não vi | Não vi | Não vi | Não vi |
| Subir o projeto inteiro | Não | Sim, com dependências | Sim | Sim | Coleções |
| Detecta scripts do projeto | Não | Sim | Sim | Sim | Sim |
| Diz quem está usando a porta | Não | Sim | Não vi | Sim | Não vi |
| Variáveis de ambiente por comando | Não | Sim, com perfis | Não vi | Sim | Sim |
| Configuração versionada no repositório | Não | Não (decisão deles) | Sim (`solo.yml`) | Sim (`.devwebui`) | Não vi |
| Histórico de erros ou execuções | Não | Log unificado | Não vi | Sim, sem repetições | Sim |
| Agentes de IA (MCP ou CLI) | Não | Sim | Sim | Sim | CLI |
| Exportar e importar | Sim | Não vi | Não vi | Via arquivo | Não vi |

**Editor, terminal e API:**
- **VS Code:** tasks versionadas com o repositório e, em comandos que falham, o botão [Explain/Fix com Copilot](https://code.visualstudio.com/docs/editing/copilot-smart-actions) quando a integração do shell detecta a falha. Fica preso ao editor.
- **Warp:** permite [anexar um bloco com erro à IA](https://docs.warp.dev/agents/local-agents/agent-context/blocks-as-context/). Exige trocar de terminal.
- **Bruno:** muito mais completo em API. A versão 3 ganhou terminal embutido; não vi gestão de comandos do projeto.

## 3. A ideia de guardar erros para a IA

**A base já existe no mercado.** O Warp anexa o erro à IA dele, o VS Code tem o Copilot, o DevWebUI guarda um log de erros que sobrevive a reinícios, e há servidores MCP que entregam erros do servidor ao agente. "Mandar o erro para a IA" sozinho não é diferencial.

**O que não vi em nenhum deles:** um pacote único com o comando, o erro e a requisição que o provocou, pronto para colar em **qualquer** IA, sem conta nem configuração.

Proposta em dois passos:

1. **Copiar erro para IA.** Botão em comando que falhou e em resposta 4xx, 5xx ou sem conexão. Gera um texto com:
   - projeto, pasta, comando, terminal e código de saída;
   - últimas linhas da saída, sem códigos de cor;
   - requisição e resposta, quando houver, mais a saída do servidor naquele momento.
2. **Caderno de erros.** Lista por projeto, agrupando repetidos com contador, para consultar e copiar depois.

Cuidados:
- Saída de terminal pode conter senhas e tokens. Apagar valores conhecidos, mostrar o texto antes de copiar e nunca enviar nada pela rede.
- O caderno grava saída em disco, o que muda a decisão atual de não restaurar saídas. Precisa de limite de tamanho, botão de limpar e ficar fora do arquivo exportado.

## 4. O que trazer, em ordem

| # | Função | Por quê |
|---|---|---|
| 1 | Copiar erro para IA | Pequena, visível e amarra comandos com requisições |
| 2 | Subir o projeto inteiro | Quem já usa esses gerenciadores espera isso |
| 3 | Detectar scripts (`package.json`, `pyproject.toml`), com revisão antes de salvar | Reduz o trabalho do primeiro uso |
| 4 | Mostrar quem ocupa a porta | Resolve uma dor frequente |
| 5 | Caderno de erros | Complementa o item 1 |
| 6 | Arquivo de comandos no repositório | O time herda os comandos. Importar nunca executa nada |

**Deixar de fora por enquanto:** orquestração de agentes, gráficos de CPU e memória, acesso remoto por SSH, macOS e Linux. É terreno em que os outros já estão à frente.

## 5. Posicionamento

Hoje:
> Os comandos e as chamadas de API de cada projeto num só lugar, fora do editor. Nada roda sem você mandar.

Com os itens 1 e 2:
> Suba o projeto, teste a API e, quando quebrar, leve o erro completo para a IA que você quiser.

Usar "não conheço outro que faça", nunca "é o único".

## 6. Antes de publicar
- Não há arquivo de licença no repositório.
- Não há pacote para download gerado.
- A landing page promete um instalador; o plano prevê pacote portátil.
