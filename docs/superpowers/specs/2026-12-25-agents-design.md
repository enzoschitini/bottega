# Agentes no Bottega (primeira entrega)

**Objetivo:** disparar e acompanhar agentes do Claude Code dentro do app, com a aparência aprovada na V11 do protótipo.

## Abordagens
- **A (escolhida):** o app executa `claude -p` com entrada e saída `stream-json` e desenha a conversa. Dá permissões com botões, anexos como imagem e lista de mudanças. Custo: depende do protocolo do CLI.
- **B:** o `claude` interativo numa aba de terminal. Mais simples, mas sem a tela aprovada.

## Escopo
- Home na ordem Processos, Agentes, Métricas; quadro por estado; agentes na barra lateral; aba do agente.
- Pedidos de permissão (`--permission-mode manual`); Permitir/Negar. As permissões que o usuário já liberou no Claude Code continuam valendo.
- Prints por botão, Ctrl+V e arrastar; enviados como blocos de imagem, sem arquivo em disco. Até 5 MB cada (PNG, JPEG, GIF, WebP).
- "Mudanças": montada a partir das edições de arquivo que o agente fez (não usa git).
- "Mandar para um agente" no comando que falhou (texto com segredos mascarados).

## Fora do escopo
Cópia isolada (worktree), merge, descarte de mudanças, outros agentes (Codex, Gemini) e comparação.

## Entre uma abertura e outra
As conversas ficam em `data/agents.json` (texto puro, com as imagens anexadas). Fechar o app encerra os processos; a próxima mensagem retoma a conversa com `--resume`. Nada volta a rodar sozinho.

## Exportar e importar
O `data.json` guarda em `agents` cada chat sem o histórico (nome, projeto, modo, modelo, esforço, favorito), então a exportação leva os chats e a importação os recria vazios. Importar um arquivo sem um projeto encerra e apaga os chats dele.

## Partes
- `bottega/core/agent.py`: `AgentManager`, um processo por agente em um Job Object próprio.
- `bottega/bridges/agent.py`: ponte `agent` (ver `contratos.md`).
- `bottega/ui/js/agents.js` e `css/agents.css`.
- Testes usam `tests/fake_claude.py`; nenhum teste executa o Claude de verdade.
