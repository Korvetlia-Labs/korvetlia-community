# Roadmap — Korvetlia Community

> Princípio: nada é marcado como concluído sem build/teste real na plataforma correspondente.
> Status abaixo refletem a evidência disponível; detalhes por release ficam no CHANGELOG.

## Agora (núcleo)

- [x] Fundação: arquitetura em camadas, SQLite com migrações, esquema canônico
- [x] CRM + pipeline, catálogo/estoque, vendas/compras integradas
- [x] Financeiro completo (parciais, transferências neutras, estornos, projeção)
- [x] Calculadoras com Decimal + testes
- [x] Dashboard/relatórios sobre dados reais, bibliotecas de templates e kits (originais, MIT)
- [x] Planilha ODS/XLSX independente (recalculada no LibreOffice em teste)
- [x] Importação/exportação/backup validados; API local opcional; CI com Actions por SHA

## Continuidade (pós-auditoria)

- [x] Projetos dedicados com tarefas e progresso; comissão por vendedor em vendas
- [x] Inventário guiado (contagem física com ajustes auditáveis)
- [x] Encargos de atraso postáveis (idempotentes por dia) além do cálculo informativo
- [x] Importação direta de ODS/XLSX (abas da nossa planilha), OFX (extrato) e XML de registros
- [x] Tela de Extrato com conciliação; navegação em pt-BR (fase inicial exclusiva)

## Em seguida

- [x] Captura de tela real do painel atualizada (site) a partir da interface redesenhada
- [x] Arquivos oficiais de marca aplicados (`assets/brand/original/` + otimizados/ícones)
- [x] Interface responsiva: shell adaptativo, telas roláveis, auditoria de layout automatizada
- [x] Builds de distribuição validados em CI:
  - Linux x86_64 e ARM64: AppImage, DEB, RPM, TAR.GZ (janela real no Xvfb)
  - Windows x64: ZIP portátil + instalador EXE (smoke do bundle)
  - macOS Apple Silicon e Intel: DMG, PKG, ZIP (smoke do bundle); Universal2 pendente de publicação
- [x] Android: APK release e AAB assinados com keystore próprio, verificados e testados no emulador (APK de produção)
- [ ] iOS: IPA instalável depende de certificados/perfil Apple do proprietário (workflow pronto; alternativas gratuitas documentadas)

## Extensões futuras (sem promessa de prazo)

- [ ] Mobile iOS/IPA com cadeia oficial completa (Android já publicado com APK/AAB assinados)
- [ ] Connector Hub: integrações apenas com APIs oficiais, testes e documentação (nenhuma anunciada antes disso)
- [ ] Outros locales somente se a comunidade solicitar e aprovar (produto inicialmente pt-BR)
- [x] Exportação universal em ODS/XLSX/CSV/PDF/Markdown/JSON e importação OFX/XML/planilhas (implementadas e testadas)


---

## Sprints de evolução — v0.7.0+ (execução contínua)

> Cada sprint entrega software testado e documentado. A ordem prioriza fundação e
> integridade de dados antes de ampliar funcionalidades.

### Sprint 1 — Estabilização e expansão estrutural (CONCLUÍDO — 2026-12-24)
- **Objetivo:** eliminar a falha de concorrência SQLite, zerar dívida de lint/tipagem/segurança
  estática e criar a base do esquema 5 (CRM/ERP/documentos/relatórios).
- **Funcionalidades:** histórico de pipeline, lotes/validade/localização, documentos anexos,
  metas de vendas, DRE gerencial, fechamento financeiro, conversão de orçamento, tarefas com
  prioridade/subtarefas, KPIs do painel, telas Relatórios e Documentos, endpoints e datasets.
- **Arquivos/módulos:** `core/repositories/database.py`, `core/services/{crm,catalog,document,
  sales,finance,project,dashboard}_service.py`, `api/app.py`, `core/exports/datasets.py`,
  `core/domain/dates.py`, `app/{theme,ui,screens,reports_screens,main}.py`, `schema/migrations/005_*`,
  `schema/*.json`, `tests/test_expansion_v070.py`, `tests/test_api_expansion_v070.py`.
- **Dependências:** nenhuma externa nova; Python 3.11+, SQLite, Kivy, FastAPI opcional.
- **Alterações no banco:** migração aditiva 005 (novas tabelas/colunas/índices).
- **Testes:** pytest integral (210), Ruff, mypy, Bandit, pip-audit, `app.main --check`.
- **Critérios de aceitação:** todos os testes verdes; migrações antigas (1–4) preservam dados;
  backup/restauração incluem anexos; `integrity_check == ok`. **Atendido.**
- **Riscos:** lock global de conexão (gargalo em volumes altos); BLOB de documentos aumenta
  backup — mitigado por limite de 25 MB e documentado.

### Sprint 2 — Fundação administrativa e permissões (CONCLUÍDO — 2026-12-24)
- **Objetivo:** introduzir usuários locais, perfis/permissões, empresas/filiais/departamentos e
  trilha de auditoria consultável, mantendo operação offline.
- **Funcionalidades:** login local opcional (hash forte), papéis (admin/gestor/operador/leitura),
  permissões por serviço/ação, escopo por empresa/filial, departamentos, tela de auditoria,
  configurações da empresa.
- **Arquivos/módulos:** `schema/migrations/006_admin_permissions.sql`, novo
  `core/services/auth_service.py`, `core/services/audit_service.py`, ajustes em serviços para
  checagem de permissão, `api/app.py` (sessão/token local), `app/settings*`.
- **Dependências:** Sprint 1.
- **Alterações no banco:** `companies`, `branches`, `departments`, `users`, `roles`,
  `user_roles`, `permissions`, `role_permissions`, `company_id`/`branch_id` aditivos.
- **Testes:** TDD de autorização por ação, senha nunca em texto puro, isolamento por empresa,
  migração 5→6 preservando dados; testes de API 401/403.
- **Critérios de aceitação:** sem login configurado o app segue local como hoje; com usuários,
  ações não autorizadas são bloqueadas no serviço e na API; auditoria filtrável.
- **Riscos:** complexidade de ON DELETE e migração de dados existentes (usar defaults seguros).
- **Resultado:** implementado (migração 006, `AuthService`, `OrganizationService`,
  `AuditService`, RBAC em todos os serviços, isolamento por `company_id`, API `/auth` e
  `/admin`, LoginScreen/AdminScreen); 16 testes novos e 226 na suíte. Detalhes em
  [`docs/SPRINT2_ADMIN.md`](SPRINT2_ADMIN.md).

### Sprint 3 — Compras e estoque avançado (CONCLUÍDO — 2026-12-24; UI dedicada pendente)
- **Objetivo:** cobrir cotações/aprovações de compra e múltiplos depósitos com transferências.
- **Funcionalidades:** solicitação de compra, cotações por fornecedor, comparação, aprovação,
  pedido, recebimento total/parcial, depósitos/locais, transferência entre depósitos, custo
  médio ponderado; alertas de validade no painel.
- **Arquivos/módulos:** migração `007_purchasing_warehouses.sql`, `sales_service` (compras),
  `catalog_service`, novos `purchase_service`/`warehouse_service` se necessário, telas e API.
- **Dependências:** Sprint 2 (permissões para aprovações).
- **Alterações no banco:** `purchase_quotes`, `purchase_quote_items`, `warehouses`,
  `warehouse_stock`, `stock_transfers`, colunas em `purchases`/`stock_movements`.
- **Testes:** fluxo cotação→aprovação→pedido→recebimento parcial; saldo por depósito soma ao
  total; transferência neutra; cancelamento com estorno; migração preservando estoque atual.
- **Critérios de aceitação:** nenhuma quantidade de estoque diverge entre produto e depósitos;
  auditoria em todas as transições; testes de concorrência em confirmações.
- **Riscos:** custo médio exige consistência transacional rigorosa.
- **Resultado:** implementado o núcleo (migração 007, depósitos/transferências, custo médio
  ponderado, requisições/cotações/comparação/seleção/recebimento parcial, endpoints e 10
  testes novos); interface dedicada permanece no backlog de UI. Detalhes em
  [`docs/SPRINT3_PURCHASING.md`](SPRINT3_PURCHASING.md).

### Sprint 4 — CRM comercial completo (CONCLUÍDO — 2026-12-24)
- **Objetivo:** fechar o ciclo lead → oportunidade → proposta → venda com preços e lembretes.
- **Funcionalidades:** vínculo oportunidade ↔ orçamento, tabelas de preço, desconto por tabela,
  proposta comercial em PDF dedicado, lembretes locais (due_date + notificação no app),
  campos personalizados (JSON validado), segmentação por tags.
- **Arquivos/módulos:** migração `008_crm_pricing.sql`, `crm_service`, `sales_service`,
  `core/exports/pdf.py`, telas CRM/oportunidades e testes.
- **Dependências:** Sprint 2; Sprint 1 (conversão e histórico).
- **Alterações no banco:** `price_tables`, `price_table_items`, `custom_fields`, vínculo
  `sales.opportunity_id`, `activities.remind_at`.
- **Testes:** cálculo de preço por tabela, vínculo obrigatório opcional, PDF válido e sem
  injeção de HTML, lembrete sem rede, campos customizados invalidados quando malformados.
- **Critérios de aceitação:** conversão atualiza oportunidade e mantém rastreabilidade; nenhum
  recurso depende de internet.
- **Riscos:** escopo de PDF e custom fields pode crescer; limitar tipos suportados.

### Sprint 5 — Financeiro avançado (CONCLUÍDO — 2026-12-24)
- **Objetivo:** ampliar baixas, conciliação e análise gerencial por dimensão.
- **Funcionalidades:** baixa com desconto/juros/multa conciliando diferença, DRE por centro de
  custo e filial, previsão financeira semanal/mensal, conciliação assistida por importação OFX,
  fechamento com relatório de pendências.
- **Arquivos/módulos:** migração `009_finance_advanced.sql`, `finance_service`,
  `dashboard_service`, `import_export_service`, telas Relatórios/Extrato.
- **Dependências:** Sprint 2 (centros de custo por empresa).
- **Alterações no banco:** tabela `settlement_adjustments` ou colunas de desconto/juros em
  `cash_movements`/`financial_entries` (aditivo), índices por centro de custo.
- **Testes:** arredondamento Decimal, baixa que zera saldo com desconto, estorno preservando
  ajustes, DRE por centro de custo somando ao total, fechamento com pendências.
- **Critérios de aceitação:** somatórios fecham com invariantes existentes; relatórios
  exportáveis em todos os formatos.
- **Riscos:** regras fiscais/contábeis oficiais fora do escopo — manter rótulo "gerencial".

### Sprint 6 — UX/UI integral e acessibilidade (GLOBAL APLICADO; auditoria visual fina pendente)
- **Objetivo:** aplicar o design system a todas as telas e validar acesso/uso.
- **Funcionalidades:** cabeçalhos de página, estados vazios, badges de status, tabelas
  consistentes, foco/contraste, alvos de toque, mensagens de feedback, capturas atualizadas.
- **Arquivos/módulos:** `app/*_screens.py`, `app/ui.py`, `app/theme.py`,
  `scripts/ui_functional_check.py`, `docs/screenshots/`.
- **Dependências:** funcionalidades dos Sprints 2–5 para não redesenhar duas vezes.
- **Alterações no banco:** nenhuma (apenas preferências de UI em `settings`).
- **Testes:** script de UI em Xvfb (claro/escuro/densidades), verificação de contraste AA,
  navegação por teclado, ausência de texto cortado.
- **Critérios de aceitação:** todas as telas com hierarquia consistente e zero falhas no script
  funcional; evidências em CI com display virtual.
- **Riscos:** Kivy exige cuidado com altura/largura dinâmicas — manter componentes responsivos.

### Sprint 7 — Website, empacotamento e release (PARCIAL; sem publicação)
- **Objetivo:** publicar versão estável com site, pacotes e notas verificados.
- **Funcionalidades:** site Astro atualizado (somente recursos implementados), downloads da
  nova versão, changelog, SBOM, builds CI Linux/Windows/macOS/Android/iOS, checksums.
- **Arquivos/módulos:** `korvetlia-community-website/src/**`, workflows `.github/workflows/**`,
  `pyproject.toml`, `buildozer.spec`, documentação de instalação.
- **Dependências:** Sprints 1–6 concluídos e builds CI verdes; Node.js para validar o site.
- **Alterações no banco:** nenhuma.
- **Testes:** `npm run build` e verificação de links; smoke dos artefatos empacotados em cada
  plataforma; `verify-release.yml`.
- **Critérios de aceitação:** release GitHub publicada apenas após todos os artefatos
  confirmados; site sem promessas de recursos ausentes.
- **Riscos:** certificados iOS e credenciais externas; registrar bloqueios sem parar o restante.


---

## v0.8.0 — Expansão empresarial (PUBLICADA — 2026-12-24)

Prioridade P0–P4. Entregue nesta etapa (esquema 11, aditivo e retrocompatível):

- [x] **P0/P1 — Banco e integridade:** migração `011_enterprise_expansion.sql` com tabelas,
  índices, permissões por papel e teste de migração 10→11 preservando dados.
- [x] **P1 — Campos personalizados:** definições por empresa/entidade com validação de tipos,
  obrigatoriedade, opções e proteção contra exclusão de campo em uso.
- [x] **P2 — Atendimento:** chamados, interações, prazos, status, satisfação e indicadores.
- [x] **P2 — Automações e notificações locais:** gatilhos, ações, deduplicação, histórico e
  execução sob demanda sem rede.
- [x] **P2 — Agenda integrada:** visão por intervalo consolidando atividades, tarefas,
  títulos, contratos e chamados.
- [x] **P3 — Orçamento financeiro gerencial:** planejado × realizado por período, centro de
  custo e categoria (rótulo gerencial explícito).
- [x] **P3 — API local:** endpoints versionados reutilizando os serviços centrais.
- [x] **P4 — Interface e marca:** tela empresarial funcional, logo oficial com tipografia e
  capturas reais atualizadas.
- [x] **P4 — Exportação:** novos conjuntos no exportador universal ODS/XLSX/CSV/PDF/MD/JSON.
- [x] **P4 — Release:** builds multiplataforma validados, 31 assets, tag/release `v0.8.0`
  publicada, Verify release `51642721731` aprovado e website publicado (`51643283314`).

### Roadmap pós-v0.8.0 (próximo ciclo — especificado, não implementado)

Oportunidades priorizadas para v0.9.0, preservando offline-first e schema incremental:
- Formulários dinâmicos para campos personalizados em CRM/produto/contrato e filtros salvos.
- Comissões configuráveis por vendedor/categoria/produto e estorno em cancelamento.
- Ordens de serviço completas (checklists, materiais/peças, mão de obra e faturamento).
- PDV local com abertura/fechamento de caixa, sangria/suprimento e múltiplos pagamentos.
- Gestão patrimonial com depreciação gerencial e inventário de ativos.
- Relatórios personalizáveis/painéis por perfil e pesquisa global.
- Criptografia opcional de backups e mesclagem controlada de duplicados.

Próximos ciclos (especificados, não implementados):

- [ ] Comissões configuráveis por produto/categoria/vendedor e estorno em cancelamento.
- [ ] PDV local com abertura/fechamento de caixa, sangria/suprimento e múltiplas formas.
- [ ] Ordens de serviço com checklists, materiais/peças e faturamento gerencial.
- [ ] Patrimônio com depreciação gerencial e inventário patrimonial.
- [ ] Campos personalizados visíveis em formulários de CRM/produto/contrato e filtros salvos.
- [ ] Relatórios configuráveis/personalizáveis e painéis por perfil de usuário.
- [ ] Criptografia opcional de backups com gestão local de chaves.
- [ ] Pesquisa global e detecção/mesclagem controlada de duplicados.
