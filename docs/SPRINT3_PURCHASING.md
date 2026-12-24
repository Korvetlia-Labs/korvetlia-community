# Sprint 3 — Compras avançadas e múltiplos depósitos (2026-12-24)

> Estado: **núcleo implementado e validado** — **237 testes aprovados**, Ruff/mypy/Bandit
> limpos, `python -m app.main --check` OK com **esquema 7**. A interface dedicada para
> depósitos/cotações/recebimentos permanece como próximo incremento de UI (os serviços e a
> API local já expõem o fluxo completo).

## 1. Banco — migração 007

Arquivo: [`schema/migrations/007_purchasing_warehouses.sql`](../schema/migrations/007_purchasing_warehouses.sql).

- `warehouses`: depósitos/locais por empresa (`name` único por empresa, `code` único quando
  informado, `address`, `active`); empresa `default` recebe `wh-default` ("Depósito Principal")
  e novas empresas criadas por `OrganizationService` já nascem com o depósito principal.
- `warehouse_stock`: saldo por depósito × produto (`qty_milli >= 0`), com backfill dos
  produtos existentes da empresa `default` para o depósito principal.
- `stock_transfers`: histórico de transferências internas (produto, origem, destino,
  quantidade, observação, data).
- `purchase_requests` / `purchase_request_items`: requisições de compra (`PRQ-####`) com
  status `draft → submitted → approved | rejected | cancelled`.
- `purchase_quotes` / `purchase_quote_items`: cotações por fornecedor (`PCQ-####`) com
  validade, prazo de entrega, total e vínculo ao pedido gerado (`purchase_id`).
- `goods_receipts` / `goods_receipt_items`: notas de recebimento (`GR-####`) com itens
  vinculados aos itens do pedido, permitindo recebimento parcial e rastreabilidade.

## 2. Múltiplos depósitos e custo médio (`CatalogService`)

- CRUD de depósitos (`create_warehouse`, `list_warehouses`, `get_warehouse`,
  `update_warehouse`) isolado por empresa e protegido por `catalog:write/read`.
- `warehouse_stock(product_id, warehouse_id, only_available=True)`: distribuição do saldo.
- `adjust_stock` agora mantém o saldo por depósito alinhado ao total: entradas vão para o
  depósito informado ou principal; saídas consomem primeiro o principal e depois os demais
  (padrão FIFO por criação), sem saldo negativo; `adjust` (inventário) distribui/consome a
  diferença. Produtos criados com estoque inicial são alocados no depósito principal.
- `transfer_stock(product_id, from, to, qty, notes)`: transferência interna neutra no total,
  com validação de depósitos da mesma empresa, quantidades > 0 e saldo suficiente; gera
  registro em `stock_transfers` e auditoria. `list_transfers` consulta o histórico.
- **Custo médio ponderado:** entradas com custo unitário > 0 atualizam `products.cost_cents`
  por média ponderada com arredondamento half-up:
  `(saldo_anterior × custo_anterior + qtd × custo_novo) / (saldo_anterior + qtd)`.
  Aplicado também a compras (`confirm_purchase` e recebimento parcial) e lotes.
- Importação de produtos aloca o estoque inicial no depósito principal da empresa ativa.

## 3. Compras avançadas (`PurchaseService`)

Arquivo: [`core/services/purchase_service.py`](../core/services/purchase_service.py)
(permissões `purchases:read` / `purchases:write`; isolado por `company_id`).

- **Requisição:** `create_request` valida itens/produtos/estimativas, gera `PRQ-####`;
  `submit_request`, `approve_request`, `reject_request`, `cancel_request` com transições
  validadas; `get_request` retorna itens e total estimado; `list_requests` filtra status.
- **Cotações:** `create_quote` exige requisição submetida/aprovada e fornecedor da empresa,
  gera `PCQ-####` com total calculado (`_line_total` com quantidades em milésimos);
  `compare_quotes(request_id, today)` ordena por menor total, prazo e número, com `rank`,
  `is_best` e `expired`; `reject_quote`.
- **Aprovação e pedido:** `select_quote` exige requisição **aprovada**, marca a cotação como
  `selected`, rejeita as demais submetidas e cria o pedido de compra em rascunho via
  `SalesService.create_purchase`, guardando `purchase_id`; dupla seleção é bloqueada.
- **Recebimento parcial:** `receive_purchase(purchase_id, items, received_date, notes)` cria
  nota `GR-####`, valida item do pedido e quantidade (não permite exceder o pedido), dá
  entrada no estoque/depósito via `catalog.adjust_stock(..., 'purchase_receipt', commit=False)`
  atualizando custo médio, e mantém a compra em rascunho até a conclusão. Ao completar todos
  os itens, a compra é confirmada e **um único pagável** é gerado (`finance._create_entry_tx`).
  `receipt_progress` retorna status `pending|partial|complete|cancelled`, quantidades
  pedidas/recebidas/pendentes; `list_receipts` retorna histórico com itens.
- **Proteções em compras legadas:** `SalesService.confirm_purchase` rejeita compra com
  recebimentos parciais em rascunho (exige concluir pelo recebimento) e continua idempotente
  após confirmada; `cancel_purchase` rejeita qualquer compra com notas de recebimento.
  Compras sem notas continuam com o fluxo anterior (recebimento total imediato + pagável).

## 4. API local adicionada

- Depósitos/estoque: `GET/POST /stock/warehouses`, `GET/PUT /stock/warehouses/{id}`,
  `GET /stock/warehouse-stock`, `GET/POST /stock/transfers`.
- Compras: `GET/POST /purchases/requests`, `GET /purchases/requests/{id}`,
  `POST .../submit|approve|reject|cancel`, `GET/POST .../quotes`,
  `GET .../quotes/compare`, `POST /purchases/quotes/{id}/reject|select`,
  `GET /purchases/{id}/progress|receipts`, `POST /purchases/{id}/receive`.

## 5. Testes e evidências

- `tests/test_sprint3_purchasing.py` (8 testes): migração 6→7 com backfill de estoque;
  CRUD/permissões/isolamento de depósitos; transferências neutras e consumo sem negativo;
  custo médio ponderado; requisição/cotações/comparação/seleção; fluxos inválidos e rejeição;
  recebimento parcial até conclusão com depósito, estoque, custo médio, pagável único e
  bloqueios; isolamento multiempresa e permissão de leitura.
- `tests/test_api_purchasing_sprint3.py` (2 testes): endpoints de depósito/transferência com
  403 para leitor; fluxo completo requisição → cotação → comparação → seleção → recebimento
  parcial → conclusão via API.
- Suíte completa: **237 passed**; verificação estática limpa.

## 6. Limitações e próximos passos

- Interface Kivy dedicada para depósitos/transferências e fluxo de cotações/recebimento ainda
  não foi adicionada; serviços e API já funcionam (próximo incremento de UI).
- Cancelamento de compra com recebimentos não reverte notas (bloqueado com mensagem clara);
  estorno de recebimento/nota de crédito de compra fica para evolução futura.
- Custo médio é atualizado no produto; não há camada contábil de custo por depósito.
- Simulação de custo/alocação de saída usa depósito principal primeiro e depois os demais
  por ordem de criação (não há política configurável FIFO/LIFO por lote).
- Próximo sprint conforme roadmap: **Sprint 4 — CRM comercial completo**.
