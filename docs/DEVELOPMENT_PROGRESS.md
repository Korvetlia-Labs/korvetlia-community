# Registro de progresso do desenvolvimento

Atualizado em: **2026-12-24** (sessão contínua, branch `main`).
Este arquivo é o ponto de retomada: leia-o antes de continuar.

## Estado dos repositórios

- `korvetlia-community`: branch `main`, commits locais desta sessão (sem push/tag/release):
  - `fix(db): serializa acesso à conexão SQLite compartilhada entre threads`
  - `style: aplica ruff format em 20 arquivos`
  - `refactor(typing/security): corrige tipagem mypy, anota achados bandit e limpa achados de lint`
  - `feat(core): expansão v0.7 — histórico de pipeline, lotes, documentos, metas, DRE, fechamento e conversão de orçamento (schema 5)`
  - `feat(api/exports): endpoints locais e datasets ...`
  - `feat(ui): design system ... telas de Relatórios e Documentos`
  - (esta sessão de documentação/versionamento gera commits adicionais)
- `korvetlia-community-website`: atualizado nesta sessão (páginas inicial, funcionalidades,
  documentação e download) refletindo apenas recursos implementados; build Astro validado com
  Node v22.11.0 instalado localmente em `/tmp/opencode` (`npm ci` + `npm run build` → 6 páginas).
- Identidade Git local: `Jonathan de Brito <258506052+JonaDeBritoLabs@users.noreply.github.com>`.

## Concluído

### Sprint 0 — Estabilização e auditoria
- Falha `test_export_is_race_free_under_concurrency` investigada e corrigida na causa raiz
  (conexão SQLite compartilhada sem lock). Evidência: 210 testes passando.
- Ruff lint/format integrais limpos; mypy sem erros; Bandit sem achados; pip-audit sem
  vulnerabilidades conhecidas; `python -m app.main --check` OK com esquema 5.
- Auditoria documentada em `docs/AUDIT_v0.7.0.md` (matriz CRM+ERP, banco, design system,
  suite, riscos e roadmap).

### Sprint 1 — Expansão estrutural (v0.7.0 em desenvolvimento)
- Migração `schema/migrations/005_crm_erp_expansion.sql` (aditiva) + `SCHEMA_VERSION=5` +
  `schema/*.json` + `core/embedded_data.py` regenerado.
- Funcionalidades implementadas com testes (TDD, vermelho antes do código):
  - CRM: `opportunity_history`, `move_opportunity` idempotente, `pipeline_summary` com
    `weighted_expected_cents`, `won_value_cents`, `lost_value_cents`.
  - Estoque: `products.max_stock_milli/location/barcode`, `get_by_barcode`, `overstock`,
    `stock_valuation_cents`, `receive_lot`, `consume_lot`, `list_lots`, `expiring_lots`.
  - Documentos: `DocumentService` (`add_document`, `add_document_from_file`, `list_documents`,
    `get_document`, `export_document`, `delete_document`), limite 25 MB, SHA-256, nome seguro.
  - Vendas: `convert_sale` (orçamento→pedido→venda/OS, conversão única),
    `set_goal`/`list_goals`/`goal_progress`.
  - Financeiro: `close_period`/`reopen_period`/`is_period_closed`/`list_closings` com bloqueio
    de competência/caixa; `income_statement` (DRE gerencial por competência e categoria).
  - Projetos: prioridade, subtarefas em cascata, `update_task`, `delete_task`,
    `complete_task(done=...)` com `completed_at`, `overdue_tasks`.
  - Dashboard: `stock_value_cents`, `active_projects_count`, `overdue_activities_count`,
    `overdue_tasks_count`, delegação de `income_statement`.
- API local: endpoints de vendas/compras/conversão/confirmação, oportunidades/histórico, lotes,
  documentos (base64), metas, DRE, fechamento/reabertura e tarefas (atualizar/concluir/excluir).
- Exportação: datasets `documents`, `stock_lots`, `sales_goals`.
- UI: tokens de design (`SPACE`, `TYPE`, `RADIUS`, `SEMANTIC`), novos componentes (`Card`
  com superfície/borda, `SectionHeader`, `KpiCard`, `Badge`, `Divider`, `EmptyState`),
  painel com KPIs, telas `ReportsScreen` e `DocumentsScreen`, navegação e rótulos pt-BR.
- UI: `SalesScreen` ganhou conversão de orçamento/pedido e painel de meta do mês;
  `ProjectsScreen` ganhou prioridade, subtarefa, reabertura e exclusão de tarefa.
- Versão `0.7.0` em `pyproject.toml`, `buildozer.spec` (`android.numeric_version = 700`), API e
  `CHANGELOG.md` (release **não** publicada; tag/release não criadas).
- Empacotamento local validado: `pip wheel . --no-deps` gerou
  `korvetlia_community-0.7.0-py3-none-any.whl` (111 arquivos, inclui `DocumentService` e
  migração 5 embutida); instalação em diretório isolado + `python -m app.main --check` a partir
  de fora do repositório → `schema=5 integrity=ok` (ícone não resolvido por `PYTHONPATH`
  isolado, esperado fora do sysconfig).

## Decisões arquiteturais

- **Thread safety:** lock `RLock` por `Database`, com proxy que embrulha cursores; operações
  nativas (`backup`, `executescript`, `row_factory`) usam `_conn` sob lock. Mantido por ser
  simples, compatível e testado sob concorrência.
- **Documentos em BLOB no SQLite:** garante que backup/restauração cubram anexos sem pastas
  externas; limite de 25 MB por arquivo; exportação sempre sem sobrescrita e modo `0600`.
- **Fechamento financeiro:** bloqueia mutações por competência (lançamentos) e por data de
  caixa (baixas, estornos, transferências, conciliação); não impede baixa de lançamento de
  competência antiga com caixa em período aberto (competência ≠ caixa). Reabertura é auditada.
- **Conversão de orçamento/pedido:** cria novo documento com itens/totais preservados e marca
  `converted_to_id` no origem, impedindo duplicidade; não altera o documento original.
- **Metas:** meta geral usa `seller_party_id=''`; metas por vendedor são independentes;
  realizado considera vendas confirmadas/pagas do mês de competência.
- **DRE gerencial:** regime de competência, exclui cancelados, quebra por categoria; não é
  demonstração contábil oficial nem apuração fiscal (documentado na API e na UI).

## Testes executados (última verificação)

- `python -m pytest -q` → **210 passed**
- `ruff check .` → **All checks passed!**
- `ruff format --check .` → **149 files already formatted** (revalidar após docs)
- `mypy core app api --ignore-missing-imports` → sem erros
- `bandit -r core api app` → sem achados
- `pip-audit --skip-editable` → sem vulnerabilidades conhecidas
- `python -m app.main --check` → `CHECK OK app=korvetlia-community schema=5 integrity=ok icon=True`

## Bloqueios externos

- **Korvetlia Suite:** código/documentação não disponíveis; paridade pendente (`docs/SUITE_PARITY.md`).
- **Display X11/Wayland:** ausente → teste funcional de UI com janela não executado.
- **Python 3.11–3.13:** apenas 3.14.4 disponível; versões suportadas não executadas localmente.
- **Certificados iOS / empacotamento multiplataforma:** não gerados nesta sessão; release não
  publicada.

## Próximas tarefas (retomada imediata — Sprint 2)

1. Fundação administrativa: tabelas de empresas/filiais/departamentos, usuários locais com
   hash de senha, perfis e permissões por ação; aplicar verificação de permissão nos serviços
   críticos; tela de log de auditoria; testes de autorização.
2. Compras: cotações, comparação, aprovação e recebimento parcial; múltiplos depósitos.
3. CRM comercial: vínculo oportunidade ↔ orçamento, tabelas de preço, proposta PDF, lembretes.
4. Financeiro: baixa com desconto/juros/multa; DRE por centro de custo.
5. Empacotar e validar mudanças em CI (Linux/Windows/macOS/Android/iOS); somente então decidir
   publicação de release 0.7.0. O site já foi atualizado e seu build validado localmente.
