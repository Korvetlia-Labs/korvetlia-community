# Korvetlia Community v0.8.0 — notas de lançamento (em preparação)

> **Status:** em desenvolvimento. A release pública v0.8.0 somente será publicada após
> builds multiplataforma, validações de artefatos, CI e atualização do website.

## Destaques

- **Campos personalizados por empresa e entidade** com tipos texto, número, data, booleano e
  seleção; obrigatoriedade, opções validadas e proteção contra exclusão de campos em uso.
- **Atendimento empresarial local:** chamados numerados, prioridades, prazos, interações,
  ciclo de status, avaliação de satisfação e indicadores reais.
- **Automações locais e notificações offline:** regras para títulos vencidos, atividades
  próximas, contratos expirando, estoque baixo e chamados atrasados; ações de notificação ou
  criação de tarefa; deduplicação e histórico de execução.
- **Agenda integrada:** visão por período de atividades, tarefas, títulos financeiros,
  contratos e chamados.
- **Orçamento financeiro gerencial:** planejado × realizado por período, centro de custo e
  categoria, com rótulo gerencial explícito.
- **Integração completa:** migração aditiva 11, serviços com permissões (`support:*`,
  `automation:*`, `customfields:*`), endpoints REST locais, tela Kivy funcional, conjuntos de
  exportação e testes automatizados.
- **Identidade:** logo oficial com tipografia no login, barra lateral e rodapé; documentação
  e website autônomos, sem referências promocionais a outros produtos.

## Migração e compatibilidade

- Banco: schema 10 → 11 automático na abertura, sem perda de dados (testado).
- Backup/restauração e exportações existentes preservados.
- API local continua opcional, restrita a loopback e com RBAC por sessão quando há usuários.

## Pendências antes da publicação

- Executar a suíte completa de testes, Ruff, mypy, Bandit e pip-audit.
- Construir e validar artefatos multiplataforma no GitHub Actions.
- Atualizar website com downloads reais da v0.8.0, notas, capturas e matriz de plataformas.
- Publicar tag/release e confirmar checksums/downloads.
