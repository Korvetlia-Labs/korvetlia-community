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
| `activities` | Histórico/follow-ups do CRM: ligação, e-mail, reunião, tarefa, nota; vencimento e conclusão |
| `opportunity_history` | Histórico de mudanças de etapa do pipeline (origem → destino, data) |
| `stock_lots` | Lotes de produto: código, validade, localização e saldo em milésimos |
| `documents` | Anexos locais por entidade (BLOB no SQLite, SHA-256, até 25 MB, metadados) |
| `sales_goals` | Metas de vendas por período AAAA-MM (equipe ou vendedor) |
| `financial_closings` | Períodos financeiros fechados (bloqueio de mutações; reabertura auditada) |
| `contracts` | Contratos com número `CTR-####`, valor, vigência e status |
| `payment_methods` | Formas de pagamento (Pix, boleto, cartões…) — base prévia na migração 2 |
| `projects` / `project_tasks` | Projetos (`PRJ-####`) e tarefas com progresso, prioridade, subtarefas e conclusão |
| `sales.seller_party_id` / `commission_pct_x100` | Vendedor e comissão em pontos-base (300 = 3,00%) sobre o total confirmado |
| `sales.converted_to_id` | Conversão única de orçamento/pedido para venda/OS (documento de origem preservado) |
| `products.max_stock_milli` / `location` / `barcode` | Estoque máximo, localização e código de barras |
| `companies`, `branches`, `departments`, `org_units` | Estrutura organizacional multiempresa (empresa ativa por sessão; filial/departamento/unidade hierárquica) |
| `company_settings` | Configurações individuais chave/valor por empresa |
| `warehouses`, `warehouse_stock` | Depósitos/locais por empresa e saldo por depósito × produto |
| `stock_transfers` | Histórico de transferências internas entre depósitos (neutras no total) |
| `purchase_requests` / `purchase_request_items` | Requisições de compra (`PRQ-####`) e itens estimados |
| `purchase_quotes` / `purchase_quote_items` | Cotações de fornecedores (`PCQ-####`), comparação e vínculo ao pedido |
| `goods_receipts` / `goods_receipt_items` | Notas de recebimento (`GR-####`) para recebimento parcial/total |
| `pipeline_stages` | Etapas comerciais configuráveis por empresa (probabilidade, ganho/perda, ordem) |
| `price_tables` / `price_table_items` | Tabelas de preço e desconto por produto/empresa |
| `proposals` / `proposal_items` / `proposal_versions` | Propostas comerciais versionadas (`PROP-####`), validade e conversão em venda |
| `settlement_adjustments` | Desconto/juros/multa/principal por baixa financeira (estorno marca `reversed`) |
| `entry_allocations` | Rateio de lançamentos por centro de custo (soma = valor do lançamento) |
| `roles`, `role_permissions` | Perfis de acesso e permissões `módulo:operação` (ou `*`/`módulo:*`) |
| `users` | Usuários locais; senha em hash PBKDF2-HMAC-SHA256, bloqueio por tentativas, troca obrigatória |
| `user_sessions` | Sessões locais; hash SHA-256 do token, expiração, empresa ativa e última atividade |
| `audit_log`, `library_favorites`, `user_templates`, `settings`, `meta` | Auditoria (ator/empresa/hash encadeado, somente inserção), favoritos, cópias editáveis de templates/kits, preferências (tema), versão do esquema |

## Regras financeiras (invariantes testadas)

1. Transferência entre contas próprias **não** é receita/despesa (`transfer_in/out`).
2. Baixas parciais somam em `paid_cents` e movem o status (pendente → parcial → pago).
3. Estorno = movimento reverso + marcação do original; nunca deleção.
4. Cancelamento exige `paid_cents = 0` e preserva o lançamento.
5. Saldo da conta = saldo inicial + Σ movimentos com sinal derivado do tipo.
6. Confirmar venda/compra gera no máximo um recebível/pagável vinculado.
7. Conversão de orçamento/pedido é única e preserva o documento de origem.
8. Lote e movimento de estoque do produto ocorrem na mesma transação.
9. Período financeiro fechado bloqueia competência/competência e data de caixa até reabertura auditada.
10. DRE gerencial usa competência, exclui cancelados e não substitui demonstrações contábeis oficiais.
11. Sem usuários, o sistema opera em modo compatibilidade; com usuários, serviços exigem sessão e permissão.
12. Toda tabela de negócio é isolada por `company_id`; operações cruzadas entre empresas são rejeitadas.
13. Auditoria é somente inserção (triggers) e encadeada por hash; qualquer alteração externa é detectável.
14. Saldo por depósito (`warehouse_stock`) soma ao estoque total do produto; transferências internas são neutras.
15. Entradas com custo > 0 atualizam o custo médio ponderado do produto.
16. Recebimento parcial/total de compra gera um único pagável apenas quando o pedido é concluído.
17. Propostas versionadas preservam snapshot por versão e convertem em venda vinculada à oportunidade.
18. Baixa financeira separa caixa do principal aplicado (principal = caixa + desconto − juros − multa).
19. Rateios por centro de custo somam o valor do lançamento; DRE por centro usa rateios quando existem.

## Migrações e backup

Migrações numeradas em `schema/migrations/` aplicadas automaticamente na abertura
(`PRAGMA user_version` lógico via tabela `meta`, versão atual **6**: migração 2: atividades/contratos/pagamentos/conciliação; migração 3: projetos/tarefas e comissão em vendas; migração 4: cópias editáveis de templates; migração 5: histórico de pipeline, lotes, documentos, metas, fechamento, conversão e índices; migração 6: governança administrativa (empresas/estrutura, usuários/papéis/sessões, auditoria com hash/triggers, `company_id` nas tabelas de negócio, centros de custo/metas/fechamentos por empresa); migração 7: depósitos/transferências, requisições/cotações de compra e notas de recebimento parcial; migração 8: unicidade por empresa de SKU/conta/categoria; migração 9: CRM comercial (pipeline configurável, propostas, tabelas de preço, responsáveis/lembretes); migração 10: financeiro avançado (ajustes de baixa, rateios, relatórios)). Backup = cópia
consistente do SQLite (`sqlite3.Connection.backup`) + manifesto SHA-256 em ZIP;
restauração valida integridade, versão e hash antes de substituir; backups da v1 são migrados automaticamente após a restauração.


## Migração 11 — campos personalizados, atendimento, automações e orçamento

| Tabela | Papel |
|---|---|
| `custom_field_definitions` | Definições por empresa/entidade (`party`, `product`, `opportunity`, `sale`, `purchase`, `project`, `contract`, `document`, `ticket`), tipo, opções, obrigatoriedade, posição e ativação |
| `custom_field_values` | Valores normalizados por definição × entidade, único por `(field_id, entity_id)` |
| `support_tickets` | Chamados (`SUP-####`) com cliente, categoria, prioridade, status, responsável, prazo, satisfação e datas |
| `ticket_interactions` | Histórico de notas, respostas, mudanças de status, atribuição e resolução |
| `automation_rules` | Regras locais com gatilho, condições/ação em JSON validado, ativação e última execução |
| `automation_runs` | Histórico de execuções por regra com status e resumo |
| `notifications` | Notificações locais com destino opcional, vínculo a entidade, leitura e chave de deduplicação única por empresa |
| `financial_budgets` | Orçamento gerencial por período × centro de custo × categoria (valor em centavos) |

Permissões adicionadas aos papéis padrão: `support:read/write`, `automation:read/write`,
`customfields:read/write` (Gestor e Operador com escrita; Leitura somente leitura).
A versão atual do esquema é **11**; todas as migrações anteriores permanecem e são aplicadas
em ordem na abertura de bancos antigos.
