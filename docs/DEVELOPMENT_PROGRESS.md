# Registro de progresso do desenvolvimento

Atualizado em: **2026-12-24** (sessão contínua, branch `main`; Sprints 2–5 concluídos, Sprint 6 global aplicado, Sprint 7 pronto para CI).
Este arquivo é o ponto de retomada: leia-o antes de continuar.

## Estado dos repositórios

- `korvetlia-community`: branch `main`, commits locais desta sessão (sem push/tag/release):
  - `fix(db): serializa acesso à conexão SQLite compartilhada entre threads`
  - `style: aplica ruff format em 20 arquivos`
  - `refactor(typing/security): corrige tipagem mypy, anota achados bandit e limpa achados de lint`
  - `feat(core): expansão v0.7 — histórico de pipeline, lotes, documentos, metas, DRE, fechamento e conversão de orçamento (schema 5)`
  - `feat(api/exports): endpoints locais e datasets ...`
  - `feat(ui): design system ... telas de Relatórios e Documentos`
  - `docs(v0.7.0): auditoria, matriz CRM+ERP, paridade Suite, roadmap, progresso ...`
  - `feat(ui)/docs: conversão e metas em Vendas, prioridade/subtarefas em Projetos, ...`
  - `feat(admin): Sprint 2 — empresas/filiais/departamentos/unidades, usuários, RBAC, sessões, auditoria encadeada, isolamento por empresa, API e UI` (`4d45a8c`)
- `korvetlia-community-website`: atualizado nas sessões dos Sprints 1 e 2 (páginas inicial,
  funcionalidades, documentação e download) refletindo apenas recursos implementados; build
  Astro validado com Node v22.11.0 local em `/tmp/opencode` (`npm ci` + `npm run build` → 6
  páginas) após o Sprint 2.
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

### Sprint 2 — Fundação administrativa, governança e permissões (CONCLUÍDO — 2026-12-24)
- Migração aditiva `schema/migrations/006_admin_governance.sql` (esquema 6): `companies`,
  `branches`, `departments`, `org_units`, `company_settings`, `roles`, `role_permissions`,
  `users`, `user_sessions`; `company_id` nas tabelas de negócio; reconstrução preservando
  dados de `cost_centers`/`sales_goals`/`financial_closings`; auditoria com ator/empresa/hash
  e triggers de imutabilidade; índices de isolamento. `schema/*.json` e
  `core/embedded_data.py` atualizados.
- Segurança local (`core/domain/security.py`): PBKDF2-HMAC-SHA256 (210k iterações, salt
  aleatório, comparação em tempo constante), política de senha, `ContextVar` de ator/empresa,
  `require_permission` no serviço e `@requires` por módulo/operação, exceções 401/403.
- `AuthService`: bootstrap do primeiro admin, usuários, papéis/permissões, sessões com token
  hash SHA-256 e expiração, bloqueio após 5 tentativas por 15 min, ativação/desativação,
  reset administrativo, troca de senha, revogação de sessões, troca de empresa ativa.
- `OrganizationService`: empresas, filiais (código único por empresa), departamentos,
  unidades hierárquicas sem ciclos, configurações por empresa; centro de custo integrado à
  filial/departamento em `FinanceService`.
- `AuditService`: consulta filtrada e verificação da cadeia de hashes; `Database.audit`
  registra ator/empresa/data/hash e triggers bloqueiam UPDATE/DELETE.
- Isolamento por empresa em CRM, Catálogo/Estoque, Vendas/Compras/Metas, Financeiro/DRE/
  Fechamento, Projetos, Contratos, Documentos, Dashboard, Import/Export; Biblioteca protegida
  por permissões. Validações cruzadas rejeitam entidades de outra empresa.
- API: middleware de sessão Bearer quando há usuários (modo compatibilidade sem usuários),
  endpoints `/auth/*`, `/admin/*` (empresas, estrutura, settings, usuários, papéis, sessões,
  auditoria/verify), 401/403/422.
- UI: `LoginScreen` (bloqueio quando há usuários), `AdminScreen` no menu Sistema (bootstrap,
  empresa ativa, estrutura, usuários, perfis, auditoria, logout), tratamento de permissão no
  painel/shell; navegação e rótulos pt-BR (`nav.admin`, `unit_kind`).
- Testes novos: `tests/test_sprint2_admin.py` (10) e `tests/test_api_admin_sprint2.py` (4);
  suíte completa **226 passed**; migrações 1→6 incluídas em `test_integrity_v060`.
- Docs: `docs/SPRINT2_ADMIN.md`; evidências de Ruff/mypy/Bandit/pip-audit/app --check.

### Sprint 3 — Compras avançadas e múltiplos depósitos (CONCLUÍDO — núcleo; UI dedicada pendente)
- Migração `007_purchasing_warehouses.sql` (esquema 7): `warehouses`, `warehouse_stock`,
  `stock_transfers`, `purchase_requests/items`, `purchase_quotes/items`, `goods_receipts/items`;
  depósito principal semeado e backfill do estoque existente; novas empresas criam depósito
  principal automaticamente; `schema/*.json` e `embedded_data.py` atualizados.
- `CatalogService`: CRUD de depósitos (por empresa, permissões `catalog:*`), saldo por
  depósito (`warehouse_stock`), transferências internas neutras auditadas, consumo
  principal-primeiro sem negativo, alocação automática do estoque inicial/importado e
  **custo médio ponderado** em entradas com custo > 0.
- `PurchaseService`: requisição (`PRQ-####`, transições draft→submitted→approved/rejected/
  cancelled), cotações por fornecedor (`PCQ-####`), comparação por total/prazo com `rank`,
  `is_best` e `expired`, seleção gera pedido de compra (rascunho) e rejeita concorrentes,
  recebimento parcial/total (`GR-####`) com progresso, estoque/depósito/custo médio e
  pagável único na conclusão; bloqueios em `confirm_purchase`/`cancel_purchase` legados.
- API: endpoints `/stock/warehouses`, `/stock/warehouse-stock`, `/stock/transfers`,
  `/purchases/requests` (+submit/approve/reject/cancel/quotes/compare), `/purchases/quotes/
  {id}/reject|select`, `/purchases/{id}/progress|receipts|receive`.
- Testes novos: `tests/test_sprint3_purchasing.py` (8) e `tests/test_api_purchasing_sprint3.py`
  (2); suíte completa **237 passed**; migrações 1→7 verificadas (parametrização inclui 6).
- Docs: `docs/SPRINT3_PURCHASING.md`.
- Pendências de UI: tela dedicada de depósitos/transferências e fluxo visual de
  requisições/cotações/recebimento (serviços + API prontos).

### Fechamento de pendências Sprints 2/3 (CONCLUÍDO)
- Migração 8: unicidade de SKU de produto, nome de conta financeira e categoria (kind+nome)
  passa a ser por empresa (reconstrução preservando IDs/dados/FKs).
- `must_change_password` bloqueia serviços/API (403) até a troca; UI `ChangePasswordScreen`
  obrigatória antes do shell; login mostra aviso após troca.
- Telas Kivy `WarehousesScreen` (depósitos/transferências) e `PurchaseAdvancedScreen`
  (requisição → cotação → comparação → seleção → recebimento parcial), integradas à navegação
  e testadas headless (SDL dummy) com serviços/persistência.
- Auditoria/isolamento de compras e administração cobertos por testes de API/serviço.

### Sprint 4 — CRM comercial completo (CONCLUÍDO)
- Migração 9: `pipeline_stages` (configurável por empresa, padrão semeado), oportunidades com
  responsável/motivo de perda, histórico com motivo, atividades com responsável/prioridade/
  lembrete/conclusão, `price_tables/items`, `proposals/items/versions`, vínculos
  `sales.opportunity_id`, `sales.price_table_id`, `contracts.sale_id`.
- Serviços: `CrmService` (etapas, perda, atribuição, lead, timeline, relatórios),
  `PriceTableService`, `ProposalService` (versões, validade, envio, aceite/conversão em venda,
  PDF); `SalesService` aplica tabela de preços/oportunidade; `ContractService` vincula venda;
  documentos aceitam `proposal`.
- API `/crm/*`, `/price-tables*`, `/proposals*`; UI `CommercialScreen`; testes 6+2+UI.

### Sprint 5 — Financeiro avançado (CONCLUÍDO)
- Migração 10: `cash_movements.principal_cents`, `settlement_adjustments`,
  `entry_allocations`.
- `FinanceService`: baixa com desconto/juros/multa e estorno do principal; rateios por centro
  de custo; DRE por centro; fluxo realizado/projetado; checklist de fechamento.
- API `/finance/*` avançado; UI `FinanceAdvancedScreen`; testes 5+2+UI.

### Sprint 6 — Redesign e design system (GLOBAL APLICADO; auditoria visual fina pendente)
- Tokens de tema/gráficos, componentes estilizados, BaseScreen com cabeçalho/divisória em
  todas as telas, contraste WCAG AA testado, novas telas integradas ao design system.
- Testes `test_design_system_sprint6.py` e UI headless.

### Sprint 7 — Website, distribuição e prontidão (PARCIAL; sem release)
- Site atualizado com recursos reais e links de documentação; build Astro validado.
- CI atualizado com `ruff format --check`, `mypy` e `bandit`; wheel local validada.
- **Decisão:** não publicar 0.7.0 (builds multiplataforma não executados, auditoria visual
  fina pendente, Suite sem acesso). Detalhes em `docs/SPRINT7_RELEASE_READINESS.md`.

### Fase final 0.7.0 — validação e release (em andamento)
- Commits enviados ao `main` remoto (fast-forward): software `3712ead`; website `9f15f6e`.
- CI remoto `51597387675` (push main): **success** (lint, format, mypy, bandit, pytest com
  Xvfb, planilha, pip-audit).
- Builds remotos concluídos com sucesso:
  - Packaging Linux `51597404346` (x86_64 + ARM64)
  - Packaging Windows `51597409261` (x64)
  - Windows ARM64 `51597418333` (nativo)
  - Packaging macOS `51597413759` (arm64, x86_64, universal2)
- iOS `51597427474`: **success** (IPA ARM64 não assinado, Mach-O arm64, sem _CodeSignature).
- Android `51597422853`: **success** (APK/AAB assinados + emulador API 33; artefatos baixados e validados).
- Artefatos baixados/validados localmente: Linux x86_64 TAR.GZ/AppImage/onefile `--check`
  schema 10; migração v9→v10 com binário empacotado; backup/restauração; wheel/sdist em
  instalação isolada; arquiteturas ELF/PE/Mach-O verificadas; SBOM e planilhas regenerados.
- Checklist: `docs/RELEASE_CHECKLIST_v0.7.0.md`; notas: `docs/RELEASE_NOTES_v0.7.0.md`.
- Android `51597422853` e iOS `51597427474`: **success**; artefatos baixados e validados
  (APK/AAB zip íntegro, libs arm64-v8a, emulador API 33; IPA Mach-O arm64 sem _CodeSignature).
- **Release `v0.7.0` publicada** em `cfc6203` com **31 arquivos** (30 artefatos + SHA256SUMS.txt):
  https://github.com/Korvetlia-Labs/korvetlia-community/releases/tag/v0.7.0
- `verify-release.yml` run `51602920323`: **success** (todos os assets baixados, SHA256SUMS e
  cobertura conferidos).
- Website atualizado (`releases.js` v0.7.0), build Astro OK e 32 links de download verificados
  (todos HTTP 200/302).
- Runs de empacotamento disparados pela tag `v0.7.0` (redundantes, apenas artifacts do Actions):
  Packaging Linux `51602152726` success; Packaging Windows `51602152572` success; Packaging
  macOS `51602152521`, Android `51602152584`, Windows ARM64 `51602152695` em andamento.
- Website deploy `51603094778`: **success** (GitHub Pages); página pública e download 200 com v0.7.0.
- CI pós-docs `51603089241`: **success**.
- Runs da tag ainda em andamento (redundantes, apenas artifacts do Actions): Packaging macOS
  `51602152521`, Android `51602152584`, Windows ARM64 `51602152695`.
- **Próximo passo:** acompanhar os runs da tag até concluir e iniciar o próximo ciclo de expansão
  funcional pós-0.7.0 (ex.: campos personalizados, notificações locais, recorrências editáveis).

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

- `python -m pytest -q` → **265 passed**
- `ruff check .` → **All checks passed!**
- `ruff format --check .` → **176 files already formatted**
- `mypy core app api --ignore-missing-imports` → sem erros
- `bandit -r core api app` → sem achados
- `pip-audit --skip-editable` → sem vulnerabilidades conhecidas
- `python -m app.main --check` → `CHECK OK app=korvetlia-community schema=10 integrity=ok icon=True`
- `scripts/ui_functional_check.py` (display real) → **101 verificações ok, 0 falhas**
- `scripts/ui_layout_audit.py` → 0 problemas; `scripts/ui_popup_audit.py` → 0 problemas
- Capturas reais de todas as telas em `docs/screenshots/` (`scripts/capture_screenshots.py`)
- `npm run build` (site) → 6 páginas Astro; wheel 0.7.0 local + `--check` isolado (schema 10)

## Bloqueios externos

- **Korvetlia Suite:** código/documentação não disponíveis; paridade pendente (`docs/SUITE_PARITY.md`).
- **Display X11/Wayland:** ausente → teste funcional de UI com janela não executado.
- **Python 3.11–3.13:** apenas 3.14.4 disponível; versões suportadas não executadas localmente.
- **Certificados iOS / empacotamento multiplataforma:** não gerados nesta sessão; release não
  publicada.
- **Teste de UI com janela:** continua sem display X11/Xvfb; `LoginScreen`/`AdminScreen` foram
  validados por compilação/importação e testes de serviço/API, não por interação com janela.

## Próximas tarefas (retomada)

1. Executar `scripts/ui_functional_check.py` em ambiente com Xvfb/desktop e concluir
   auditoria visual fina das telas antigas (Sprint 6).
2. Acionar CI/empacotamento multiplataforma (Linux ARM64, Windows x64/ARM64, macOS ARM64/
   Intel, Android/iOS) e validar artefatos/checksums; só então decidir release 0.7.0.
3. Campos personalizados e notificações locais de lembrete (evolução CRM).
4. Paridade com Korvetlia Suite permanece bloqueada até acesso a código/documentação.
