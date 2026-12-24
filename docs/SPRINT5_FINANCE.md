# Sprint 5 — Financeiro avançado (2026-12-24)

> Estado: **implementado e validado** — serviços, API, UI headless e testes; suíte total
> **265 passed**; esquema **10**. Relatórios são gerenciais, não escrituração contábil/fiscal oficial.

## Entregue
- **Baixas com ajustes** (`FinanceService.settle`): `amount_cents` é o caixa; principal
  aplicado = caixa + desconto − juros − multa; validações de negativos, principal > 0 e saldo;
  `cash_movements.principal_cents` separa principal do caixa; `settlement_adjustments`
  registra desconto/juros/multa/principal por baixa; estorno devolve o principal e marca
  ajustes como estornados (`reversed=1`).
- **Rateios por centro de custo** (`entry_allocations`): `set_entry_allocations` valida
  centros da empresa, duplicidade, valores > 0 e soma igual ao valor do lançamento;
  `list_allocations`; isolamento por empresa.
- **DRE gerencial por centro de custo** (`income_statement_by_cost_center`): usa rateios
  quando existem, senão o centro do lançamento; totais coincidem com `income_statement`.
- **Fluxo de caixa realizado e projetado** (`cashflow_report`): abertura, recebimentos,
  pagamentos, transferências neutras, líquido e fechamento por conta e totais; projeção por
  vencimento anexada.
- **Fechamento controlado:** `closing_checklist(period)` (pendências a receber/pagar e
  status fechado/aberto); `close_period`/`reopen_period` existentes com auditoria.
- **API:** `/finance/cost-centers`, `/finance/entries/{id}/settle`,
  `/finance/movements/{id}/reverse`, `/finance/transfers`,
  `/finance/entries/{id}/allocations`, `/finance/income-statement/by-cost-center`,
  `/finance/cashflow-report`, `/finance/closings/{period}/checklist`.
- **UI:** `FinanceAdvancedScreen` (baixa com ajustes, rateio, DRE por centro, fluxo,
  checklist/fechamento/reabertura) no menu Financeiro → Financeiro avançado; testada headless.

## Testes
- `tests/test_sprint5_finance.py` (5): migração 9→10; baixa com desconto/juros/multa e
  estorno; rateios e DRE por centro; fluxo realizado/projetado e checklist; permissões e
  isolamento multiempresa.
- `tests/test_api_finance_sprint5.py` (2): endpoints financeiros avançados e 403 para leitor.
- `tests/test_ui_sprint23_integration.py`: fluxo visual de `FinanceAdvancedScreen`.

## Limitações
- Não há módulo fiscal/contábil oficial, conciliação bancária automática por arquivo além do
  OFX existente, nem rateio percentual (rateio por valor em centavos).
- Recorrências continuam gerando lançamentos individuais (sem template recorrente editável).
