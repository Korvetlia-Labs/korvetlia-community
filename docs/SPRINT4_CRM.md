# Sprint 4 — CRM comercial completo (2026-12-24)

> Estado: **implementado e validado** — serviços, API, UI headless, PDF e testes; suíte total
> **265 passed**; esquema **10**.

## Entregue
- **Pipeline configurável** (`pipeline_stages`): etapas por empresa com código, nome,
  probabilidade, posição, `is_won`/`is_lost`, ativação; padrão
  `qualification/proposal/negotiation/won/lost` semeado para empresas existentes e novas.
  `CrmService.list_stages/create_stage/update_stage/delete_stage` (etapa em uso por
  oportunidade/histórico não pode ser excluída; desative-a).
- **Oportunidades:** `opportunities` sem CHECK fixo de etapa, com `owner_user_id`,
  `owner_name`, `lost_reason`; `opportunity_history.reason`. `create_opportunity` valida
  etapa ativa e responsável; `move_opportunity(..., lost_reason)`; `lose_opportunity` exige
  motivo; `assign_opportunity`; filtros por responsável; `pipeline_summary` com motivos de
  perda.
- **Leads e relacionamento:** `convert_lead` (lead → cliente); `relationship_timeline`
  consolida atividades, oportunidades, vendas, contratos, projetos, documentos, lançamentos
  financeiros e propostas; atividades com `assigned_user_id`, `priority`, `remind_at`,
  `completed_at`, `upcoming_activities` e `overdue_activities`.
- **Tabelas de preços** (`PriceTableService`): tabelas por empresa com desconto padrão e
  itens por produto (preço/desconto); `resolve_price` calcula preço, desconto e total;
  `SalesService.create_sale(..., price_table_id=...)` aplica tabela quando o item não traz
  preço explícito.
- **Propostas comerciais** (`ProposalService`): `PROP-####`, itens, desconto, vendedor,
  comissão, tabela de preços, oportunidade e validade; `revise_proposal` incrementa versão e
  grava snapshot em `proposal_versions`; `send_proposal`, `accept_proposal`/`convert_proposal`
  (gera venda vinculada à oportunidade, move oportunidade para etapa ganha), `reject_proposal`,
  `expire_proposals`; `export_proposal_pdf` gera PDF A4 com itens/totais.
- **Integrações:** `sales.opportunity_id`, `sales.price_table_id`, `contracts.sale_id`;
  documentos aceitam entidade `proposal`; timeline e relatórios consomem dados reais.
- **Relatórios:** `conversion_report` (abertas/ganhas/perdidas, taxa, previsão ponderada,
  motivos de perda), `forecast_by_month`, `owner_performance`.
- **API:** `/crm/pipeline-stages`, `/opportunities/{id}/assign|lose`,
  `/parties/{id}/convert-lead`, `/crm/relationship/{party_id}`, `/crm/reports/*`,
  `/crm/activities/upcoming`, `/price-tables*`, `/proposals*`.
- **UI:** `CommercialScreen` (etapas, tabelas de preço, propostas, envio/aceite/PDF) no menu
  Relacionamento → Comercial; testada headless com SDL dummy ponta a ponta.

## Testes
- `tests/test_sprint4_crm.py` (6): migração 8→9 preservando dados; pipeline configurável,
  atribuição/perda/lead/relatórios; atividades/lembretes/timeline; tabelas de preço e vendas;
  propostas/versões/validade/conversão/PDF; permissões e isolamento multiempresa.
- `tests/test_api_crm_sprint4.py` (2): endpoints de pipeline/oportunidades/relatórios e de
  tabelas/propostas/conversão.
- `tests/test_ui_sprint23_integration.py`: fluxo visual completo de `CommercialScreen`.

## Limitações
- Campos personalizados e lembretes por notificação do sistema operacional não foram
  implementados (lembretes ficam registrados por data e consultáveis).
- PDF de proposta usa o gerador tabular existente (sem logotipo/assinatura).
