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
- **Com usuários cadastrados**, endpoints de negócio exigem `Authorization: Bearer <token>` obtido
  em `/auth/login` (ou `X-Korvetlia-Session`); sem usuários, o modo compatibilidade mantém os
  endpoints abertos como antes. `/health`, `/auth/login`, `/auth/bootstrap`, `/openapi.json`,
  `/docs` e `/redoc` são públicos. Token estático `KORVETLIA_API_TOKEN` continua como bypass
  administrativo explícito via `X-Korvetlia-Token`.
- Códigos: `401` sessão ausente/expirada, `403` permissão negada, `422` validação/regra de negócio.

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
| POST | `/auth/bootstrap` | Cria o primeiro administrador (somente sem usuários) |
| POST | `/auth/login` | Login local; retorna token de sessão (armazenado apenas como hash) |
| GET | `/auth/me` | Usuário/sessão atual (permissões e empresa ativa) |
| POST | `/auth/logout` | Encerra a sessão atual |
| POST | `/auth/switch-company` | Troca a empresa ativa da sessão (`company_id`) |
| POST | `/auth/change-password` | Troca a própria senha e revoga sessões |
| GET/POST | `/admin/companies` | Lista/cria empresas |
| GET/PUT | `/admin/companies/{id}` | Consulta/atualiza empresa |
| GET/PUT/GET | `/admin/companies/{id}/settings[/{key}]` | Configurações individuais por empresa |
| GET/POST | `/admin/companies/{id}/branches|departments|units` | Estrutura organizacional |
| PUT | `/admin/branches/{id}`, `/admin/units/{id}` | Atualiza filial/unidade |
| GET/POST | `/admin/users` | Lista/cria usuários locais (hash de senha nunca exposto) |
| GET/PUT | `/admin/users/{id}` | Consulta/atualiza usuário |
| POST | `/admin/users/{id}/activate|deactivate` | Ativa/desativa (revoga sessões ao desativar) |
| POST | `/admin/users/{id}/reset-password` | Recuperação administrativa de acesso |
| POST | `/admin/users/{id}/revoke-sessions` | Revoga todas as sessões do usuário |
| GET/DELETE | `/admin/sessions[/{id}]` | Lista/revoga sessões |
| GET/POST | `/admin/roles` | Lista/cria perfis |
| GET/PUT/DELETE | `/admin/roles/{id}/permissions` | Consulta/define permissões do perfil |
| GET | `/admin/permissions` | Catálogo de permissões válidas |
| GET | `/admin/audit` | Consulta auditoria com filtros (empresa ativa) |
| GET | `/admin/audit/verify` | Verifica cadeia de hashes da auditoria |
| GET/POST | `/stock/warehouses` | Lista/cria depósitos (locais de estoque) |
| GET/PUT | `/stock/warehouses/{id}` | Consulta/atualiza depósito |
| GET | `/stock/warehouse-stock?product_id=&warehouse_id=&only_available=` | Saldo por depósito |
| GET/POST | `/stock/transfers` | Histórico/criação de transferência interna entre depósitos |
| GET/POST | `/purchases/requests` | Lista/cria requisições de compra (`PRQ-####`) |
| GET | `/purchases/requests/{id}` | Requisição com itens e total estimado |
| POST | `/purchases/requests/{id}/submit|approve|reject|cancel` | Transições da requisição |
| GET/POST | `/purchases/requests/{id}/quotes` | Lista/cria cotações de fornecedores (`PCQ-####`) |
| GET | `/purchases/requests/{id}/quotes/compare?today=` | Comparação por total/prazo (`rank`, `is_best`, `expired`) |
| POST | `/purchases/quotes/{id}/reject|select` | Rejeita ou seleciona cotação (gera pedido em rascunho) |
| GET | `/purchases/{id}/progress` | Progresso de recebimento (`pending|partial|complete`) |
| GET | `/purchases/{id}/receipts` | Notas de recebimento (`GR-####`) e itens |
| POST | `/purchases/{id}/receive` | Recebimento parcial/total (estoque, depósito, custo médio e pagável na conclusão) |
| GET/POST | `/crm/pipeline-stages` | Etapas configuráveis do pipeline |
| PUT/DELETE | `/crm/pipeline-stages/{id}` | Atualiza/exclui etapa (em uso não pode ser excluída) |
| POST | `/opportunities/{id}/assign|lose` | Atribui responsável / marca perda com motivo |
| POST | `/parties/{id}/convert-lead` | Converte lead em cliente |
| GET | `/crm/relationship/{party_id}` | Timeline completa de relacionamento |
| GET | `/crm/reports/conversion|forecast|owners` | Relatórios comerciais |
| GET | `/crm/activities/upcoming?today=&days=` | Atividades/compromissos próximos |
| GET/POST | `/price-tables` | Lista/cria tabelas de preço |
| GET/PUT | `/price-tables/{id}` | Consulta/atualiza tabela |
| PUT/DELETE | `/price-tables/{id}/items/{product_id}` | Define/remove preço e desconto do produto |
| GET | `/price-tables/{id}/resolve?product_id=&qty_milli=` | Resolve preço/desconto/total |
| GET/POST | `/proposals` | Lista/cria propostas comerciais (`PROP-####`) |
| GET | `/proposals/{id}` | Proposta com itens, versões e validade |
| POST | `/proposals/{id}/revise|send|accept|reject` | Revisão versionada, envio, aceite/conversão em venda, rejeição |
| GET | `/proposals/{id}/versions` | Histórico de versões (snapshots) |
| POST | `/proposals/expire?today=` | Marca propostas vencidas como expiradas |
| GET/POST | `/finance/cost-centers` | Lista/cria centros de custo |
| POST | `/finance/entries/{id}/settle` | Baixa com caixa, desconto, juros e multa |
| POST | `/finance/movements/{id}/reverse` | Estorno de movimento (devolve principal) |
| POST | `/finance/transfers` | Transferência entre contas próprias |
| GET/PUT | `/finance/entries/{id}/allocations` | Rateio por centro de custo |
| GET | `/finance/income-statement/by-cost-center` | DRE gerencial por centro de custo |
| GET | `/finance/cashflow-report` | Fluxo de caixa realizado + projeção |
| GET | `/finance/closings/{period}/checklist` | Pendências e status do período |
| POST | `/products` | Cria produto/serviço (usado também nos testes de API) |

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


## v0.8.0 — campos personalizados, atendimento, automações e orçamento

| Método | Rota | Descrição |
|---|---|---|
| POST/GET | `/custom-fields/definitions` | Cria/lista definições (`entity_type`, `key`, `name`, `field_type`, `options`, `required`, `position`) |
| PATCH/DELETE | `/custom-fields/definitions/{id}` | Atualiza/exclui definição (exclusão bloqueada se houver valores) |
| GET/PUT | `/custom-fields/values/{entity_type}/{entity_id}` | Consulta/define valores validados da entidade |
| POST/GET | `/support/tickets` | Abre/lista chamados (filtros `status`, `priority`, `party_id`, `assignee_user_id`, `overdue_only`, `today`) |
| GET/PATCH | `/support/tickets/{id}` | Consulta/atualiza chamado |
| POST | `/support/tickets/{id}/interactions` | Adiciona nota/resposta (`kind`: note/reply/status/assignment/resolution) |
| POST | `/support/tickets/{id}/status` | Altera status (`open`, `in_progress`, `waiting`, `resolved`, `closed`, `cancelled`) |
| POST | `/support/tickets/{id}/assign` | Atribui responsável |
| POST | `/support/tickets/{id}/rate` | Avaliação de satisfação (0–5) |
| GET | `/support/metrics` | Indicadores reais (total, status, prioridade, vencidos, tempo médio, satisfação) |
| POST/GET | `/automation/rules` | Cria/lista regras (`trigger_event`, `action_type`, `conditions`, `action_config`, `active`) |
| PATCH/DELETE | `/automation/rules/{id}` | Atualiza/exclui regra |
| POST | `/automation/evaluate` | Executa todas as regras ativas para a data informada (ou hoje) |
| GET | `/automation/runs` | Histórico de execuções (filtro `rule_id`, `limit`) |
| GET | `/notifications` | Lista notificações (`unread_only`, `limit`) |
| POST | `/notifications/{id}/read` | Marca uma notificação como lida |
| POST | `/notifications/read-all` | Marca todas as notificações como lidas |
| GET | `/agenda?start_date=&end_date=&assigned_user_id=` | Agenda consolidada do intervalo |
| PUT/GET | `/finance/budgets` | Salva/lista orçamentos gerenciais (`period`, `amount_cents`, `cost_center_id`, `category_id`, `notes`) |
| DELETE | `/finance/budgets/{id}` | Exclui orçamento |
| GET | `/finance/budgets/vs-actual?period=` | Comparativo planejado × realizado (gerencial) |

Os endpoints exigem sessão e permissões `customfields:*`, `support:*`, `automation:*` ou
`finance:*` conforme a operação; sem usuários cadastrados mantém o modo compatibilidade.
