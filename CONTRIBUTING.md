# Contribuindo com o Korvetlia Community

Bem-vindo(a)! O Korvetlia Community é software livre (MIT) e cresce com a comunidade.

## Como começar

1. Faça um fork e crie uma branch a partir de `main`: `git checkout -b feat/minha-melhoria`.
2. Instale o ambiente de desenvolvimento:

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install ".[dev,api]"
```

3. Faça a alteração mais pequena e focada possível, com testes quando houver comportamento novo.

## Antes de abrir o PR

```bash
ruff check .
pytest
python scripts/generate_spreadsheet.py   # se mexer em schema/fórmulas da planilha
```

- Novos cálculos financeiros: use `Decimal` e adicione testes (incluindo limites).
- Mudanças de esquema: crie uma nova migração em `schema/migrations/`, atualize
  `schema/*.json` e verifique o teste de contrato.
- Mudanças na planilha: regenere ODS/XLSX e garanta que as fórmulas recalculam no LibreOffice.
- Não adicione telemetria, rastreadores, publicidade ou qualquer limitação artificial de uso.

## Issues e PRs

- Descreva o problema/ideia, passos para reproduzir (bugs) e o resultado esperado.
- Um PR por assunto; explique o contexto e liste como testou.
- Não inclua dados pessoais, chaves ou segredos em issues, commits ou anexos.

## Licença das contribuições

Ao enviar uma contribuição aceita, você concorda que ela seja distribuída sob a
**[MIT](LICENSE)** do projeto, mantendo seus direitos autorais como autor(a).
Não exigimos cessão de direitos nem contrato — apenas que a contribuição possa ser
publicada sob a licença do projeto.

## Segurança

Vulnerabilidades devem ser relatadas conforme [`SECURITY.md`](SECURITY.md) — nunca em issue pública.
