# API local (opcional) — Korvetlia Community

A API REST é opcional: o aplicativo desktop não depende dela. Ela é útil para
integrações locais, automações e para consultar o mesmo banco SQLite.

## Executar

```bash
pip install ".[api]"
uvicorn api.app:app --host 127.0.0.1 --port 8765
# documentação interativa: http://127.0.0.1:8765/docs
```

O banco é o mesmo caminho padrão do aplicativo (`KORVETLIA_DB` tem precedência).

## Segurança

- A API aceita **somente clientes locais** (127.0.0.1/::1) por padrão.
  Acesso remoto exige `KORVETLIA_API_ALLOW_REMOTE=1` e nunca deve ser exposto sem TLS e
  autenticação.
- Token opcional: defina `KORVETLIA_API_TOKEN` e envie `X-Korvetlia-Token` em cada requisição
  (exceto `/health`).
- As requisições são serializadas porque o SQLite local é uma conexão única.

## Endpoints

| Método | Caminho | Descrição |
|---|---|---|
| GET | `/health` | Status, versão do esquema e integridade |
| GET | `/dashboard/summary` | Indicadores do painel |
| GET | `/parties?search=&kind=` | Lista clientes/fornecedores/leads |
| POST | `/parties` | Cria parte (`name`, `kind`, `document`, `email`) |
| GET | `/products?search=` | Lista produtos e serviços |
| GET | `/finance/entries?direction=&status=` | Contas a pagar/receber |
| POST | `/finance/entries` | Cria lançamento |
| GET | `/finance/accounts` | Contas financeiras |
| GET | `/finance/projection` | Projeção de caixa por vencimento |
| GET | `/finance/payment-methods` | Formas de pagamento |
| POST | `/finance/recurring` | Cria recorrência mensal |
| POST | `/finance/entries/{id}/late-charges` | Lança multa/juros de atraso (idempotente por dia) |
| GET | `/activities?party_id=&only_open=` | Atividades |
| POST | `/activities` | Registra atividade |
| GET | `/contracts?status=` | Contratos |
| POST | `/contracts` | Cria contrato |
| GET | `/projects?status=` | Projetos |
| POST | `/projects` | Cria projeto |
| POST | `/projects/{id}/tasks` | Adiciona tarefa ao projeto |
| POST | `/stock/inventory` | Aplica contagem de inventário |
| GET | `/library/{kind}` | Templates/kits (`kind` = `templates` ou `kits`) |
| POST | `/calculators` | Calculadoras (`margin`, `markup`, `break_even`, `financing`, `discount`, `surcharge`, `commission`, `simple_interest`, `compound_interest`) |
| GET | `/sales?kind=&status=` | Lista vendas, orçamentos, pedidos e OS |
| POST | `/sales` | Cria venda/orçamento/pedido/OS com itens |
| POST | `/sales/{id}/convert` | Converte (`{"target_kind": "order|sale|service_order"}`) |
| POST | `/sales/{id}/confirm` | Confirma: baixa estoque e gera recebível |
| GET | `/purchases?status=` | Lista compras |
| POST | `/purchases` | Cria compra com itens |
| POST | `/purchases/{id}/confirm` | Confirma: entra estoque e gera pagável |
| GET | `/opportunities?status=&stage=` | Lista oportunidades |
| POST | `/opportunities` | Cria oportunidade |
| POST | `/opportunities/{id}/move` | Move etapa (`{"stage": "..."}`) |
| GET | `/opportunities/{id}/history` | Histórico de etapas |
| POST | `/stock/lots` | Recebe lote (`product_id`, `qty_milli`, `expires_on`, `location`, `lot_code`) |
| GET | `/stock/lots?product_id=&only_available=` | Lista lotes |
| POST | `/stock/lots/{id}/consume` | Consome quantidade do lote |
| GET | `/stock/expiring?today=&days=` | Lotes vencidos/a vencer |
| GET | `/documents?entity_type=&entity_id=&search=` | Metadados de anexos |
| POST | `/documents` | Anexa (`content_base64`, título, entidade, `filename`) |
| GET | `/documents/{id}?include_content=` | Metadados; com `include_content=true` retorna `content_base64` |
| DELETE | `/documents/{id}` | Exclui anexo |
| GET | `/goals?period=` | Lista metas |
| POST | `/goals` | Define/atualiza meta (`period`, `target_cents`, `seller_party_id`) |
| GET | `/goals/progress?period=&seller_party_id=` | Progresso da meta |
| GET | `/finance/income-statement?start_date=&end_date=` | DRE gerencial por competência |
| GET | `/finance/closings` | Lista períodos fechados |
| POST | `/finance/closings` | Fecha período (`period` AAAA-MM) |
| POST | `/finance/closings/{period}/reopen` | Reabre período (`reason`) |
| PUT | `/projects/{pid}/tasks/{tid}` | Atualiza tarefa (título, prazo, responsável, prioridade, notas) |
| POST | `/projects/{pid}/tasks/{tid}/complete` | Conclui/reabre (`{"done": true|false}`) |
| DELETE | `/projects/{pid}/tasks/{tid}` | Exclui tarefa (subtarefas em cascata) |

## Exemplos

```bash
curl -s http://127.0.0.1:8765/health
curl -s -X POST http://127.0.0.1:8765/parties \
  -H 'Content-Type: application/json' \
  -d '{"name": "Cliente Exemplo", "kind": "customer"}'
curl -s http://127.0.0.1:8765/library/kits
# com token:
curl -s -H "X-Korvetlia-Token: $KORVETLIA_API_TOKEN" http://127.0.0.1:8765/parties
```

Erros de validação retornam 422 com a mensagem do serviço; entradas inexistentes
(chaves estrangeiras) também são mapeadas para 422.
