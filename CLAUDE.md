# Bottega

App de Windows que organiza e executa os comandos e as requisições de API de cada projeto. Janela em Python (PySide6 + QtWebEngine), interface em HTML/JavaScript, terminal com `pywinpty` + `xterm.js`.

## Antes de escrever código, leia nesta ordem
1. `docs/superpowers/specs/2026-12-22-bottega-design.md`: o que o produto faz.
2. `docs/implementacao/README.md`: ordem, divisão entre agentes e regras.
3. `docs/implementacao/contratos.md`: interfaces entre as partes. Não altere sem avisar o usuário.
4. `docs/implementacao/seguranca.md`: o que nunca fazer na máquina do usuário. Obrigatório.
5. O arquivo da sua frente em `docs/implementacao/tarefas/`.

`prototipo/bottega.html` é a referência aprovada de aparência e comportamento. Não o edite. `prototipo/bottega-v2.html` é uma cópia antiga; ignore.

## Regras
- Código, identificadores e commits em inglês; conversa e documentação em português.
- Sem npm, bundler ou framework JavaScript. Scripts clássicos, sem ES modules.
- A interface não carrega nada da internet.
- Testes antes da implementação. Comando: `uv run pytest`.
- Não crie, altere ou apague nada fora da pasta do projeto e das pastas temporárias dos testes. Não use administrador nem mude configurações do Windows. Na dúvida, pare e pergunte.
