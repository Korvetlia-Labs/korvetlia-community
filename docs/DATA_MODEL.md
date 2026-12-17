# Modelo de dados — Korvetlia Community

Fonte única da verdade: [`schema/schema.json`](../schema/schema.json),
[`schema/enums.json`](../schema/enums.json), [`schema/relationships.json`](../schema/relationships.json)
e [`schema/migrations/`](../schema/migrations/). Este documento é um resumo.

## Convenções

- Chaves primárias: UUID (texto). Identificadores humanos secundários sequenciais:
  `REC-####`, `PAG-####`, `SAL-####`, `ORC-####`, `PED-####`, `OS-####`, `COM-####` e SKU para produtos.
- Valores monetários: **inteiros em centavos**. Quantidades: **inteiros em milésimos** de unidade.
- Datas: texto ISO `AAAA-MM-DD`. Integridade referencial ligada (`PRAGMA foreign_keys=ON`).

## Entidades principais

| Entidade | Papel |
|---|---|
| `parties` | Clientes, fornecedores, leads, empresas, pessoas (tabela única relacionada) |
| `contacts` | Pessoas de contato vinculadas a uma parte |
| `opportunities` | Pipeline comercial (etapa, valor, probabilidade, follow-up) |
| `products` | Produtos (com estoque) e serviços (sem estoque), SKU único |
| `stock_movements` | Entradas/saídas/ajustes auditáveis com referência à venda/compra |
| `sales` / `sale_items` | Orçamentos, pedidos, ordens de serviço e vendas com itens |
| `purchases` / `purchase_items` | Compras com entrada de estoque e pagável ao confirmar |
| `financial_entries` | A pagar/receber: competência, vencimento, pagos/parciais, parcelamento, vínculo venda/compra |
| `cash_movements` | Caixa por conta: receipt/payment/transfer/reversal — base dos saldos |
| `financial_accounts`, `categories`, `cost_centers` | Cadastros financeiros |
| | `activities` | Histórico/follow-ups do CRM: ligação, e-mail, reunião, tarefa, nota; vencimento e conclusão |
| `contracts` | Contratos com número `CTR-####`, valor, vigência e status |
| `payment_methods` | Formas de pagamento (Pix, boleto, cartões…) — base prévia na migração 2 |
| `projects` / `project_tasks` | Projetos (`PRJ-####`) e suas tarefas com progresso |
| `sales.seller_party_id` / `commission_pct_x100` | Vendedor e comissão em pontos-base (300 = 3,00%) sobre o total confirmado |
| `audit_log`, `library_favorites`, `user_templates`, `settings`, `meta` | Auditoria, favoritos, cópias editáveis de templates/kits, preferências (tema), versão do esquema |

## Regras financeiras (invariantes testadas)

1. Transferência entre contas próprias **não** é receita/despesa (`transfer_in/out`).
2. Baixas parciais somam em `paid_cents` e movem o status (pendente → parcial → pago).
3. Estorno = movimento reverso + marcação do original; nunca deleção.
4. Cancelamento exige `paid_cents = 0` e preserva o lançamento.
5. Saldo da conta = saldo inicial + Σ movimentos com sinal derivado do tipo.
6. Confirmar venda/compra gera no máximo um recebível/pagável vinculado.

## Migrações e backup

Migrações numeradas em `schema/migrations/` aplicadas automaticamente na abertura
(`PRAGMA user_version` lógico via tabela `meta`, versão atual **4** (migração 2: atividades/contratos/pagamentos/conciliação; migração 3: projetos/tarefas e comissão em vendas; migração 4: cópias editáveis de templates). Backup = cópia
consistente do SQLite (`sqlite3.Connection.backup`) + manifesto SHA-256 em ZIP;
restauração valida integridade, versão e hash antes de substituir; backups da v1 são migrados automaticamente após a restauração.
