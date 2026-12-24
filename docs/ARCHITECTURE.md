# Arquitetura — Korvetlia Community

## Visão geral

Aplicação desktop **offline-first** em Python + Kivy, com todo o domínio independente
da interface para ser testável sem janela e reutilizável (planilha, API local, futuros clientes).

```
┌────────────────────────────────────────────────────────────┐
│ app/  (Kivy: telas, navegação, tema) — sem regra de negócio │
├────────────────────────────────────────────────────────────┤
│ core/services/  casos de uso transacionais                  │
│   Crm · Catalog (estoque/lotes) · Sales (vendas/metas)      │
│   Finance (DRE/fechamento) · Dashboard · Documents          │
│   Library (catálogo + cópias do usuário) · Import/Export    │
│   Auth (login/sessões/RBAC) · Organization · Audit          │
│   Purchase (requisições/cotações/recebimento parcial)       │
│   PriceTable · Proposal (propostas versionadas/PDF)         │
├────────────────────────────────────────────────────────────┤
│ core/exports/       Dataset + ODS · XLSX · CSV · PDF · MD · JSON
│ core/calculations/  fórmulas puras com Decimal              │
│ core/domain/        dinheiro (centavos) · quantidades (milli)│
├────────────────────────────────────────────────────────────┤
│ core/repositories/  SQLite, migrações, backup, auditoria    │
│ core/paths.py       descoberta de recursos (repo/wheel/bundle)
└────────────────────────────────────────────────────────────┘
        ▲ esquema canônico único (schema/)  ▲ planilha ODS/XLSX (mesmas regras)
        ▲ api/ REST local opcional (127.0.0.1)
```

## Decisões e invariantes

- **Dinheiro**: `Decimal` nos cálculos, **centavos inteiros** no SQLite, arredondamento
  `ROUND_HALF_UP`. Quantidades em milésimos inteiros. Nunca float para valores financeiros.
- **Financeiro**: transferência entre contas próprias é neutra (nunca receita/despesa);
  baixas parciais atualizam `paid_cents`; estornos são movimentos reversos (histórico
  preservado); cancelamento não apaga movimentações; competência ≠ caixa.
- **Vendas/compras**: confirmar venda baixa estoque e gera no máximo **um** recebível
  (idempotente); confirmar compra entra estoque e gera no máximo um pagável.
- **Esquema canônico**: `schema/*.json` + `schema/migrations/*.sql` são a única definição
  dos dados; app e planilha derivam dela e um teste de contrato impede divergências.
- **Importação**: arquivos são não confiáveis — pré-visualização, validação, detecção de
  duplicados, aplicação transacional (tudo ou nada por erro de validação) e proteção
  anti-injeção de fórmulas em CSV.
- **Concorrência**: uma conexão SQLite por `Database`, compartilhada com `RLock` via
  `_LockedConnection`/`_LockedCursor`; operações nativas (`backup`, `executescript`) usam a
  conexão bruta sob o mesmo lock. Transações compostas (`commit=False`) preservam atomicidade.
- **Documentos**: anexos ficam no SQLite (BLOB, até 25 MB) para entrarem em backup/restauração;
  exportação segura sem sobrescrita e permissão `0600`.
- **Fechamento financeiro**: bloqueia mutações de competência/caixa no mês fechado; reabertura
  auditada. DRE gerencial por competência (não é demonstração contábil oficial).
- **Segurança local**: senhas em PBKDF2-HMAC-SHA256 com salt; sessões com token hash e
  expiração; permissões `módulo:operação` verificadas no serviço (`@requires`); sem usuários
  cadastrados o sistema opera em modo compatibilidade para não bloquear instalações antigas.
- **Multiempresa**: `company_id` nas tabelas de negócio + empresa ativa no contexto da sessão
  (`ContextVar`); operações cruzadas entre empresas são rejeitadas. Estrutura organizacional
  em `companies`/`branches`/`departments`/`org_units` e configurações por empresa.
- **Auditoria**: `audit_log` somente inserção (triggers), com ator, empresa, data/hora e hash
  encadeado verificável por `AuditService.verify_chain()`.
- **Compras e depósitos**: `warehouse_stock` mantém o saldo por depósito alinhado a
  `products.stock_milli`; transferências são neutras e auditadas; custo médio ponderado é
  recalculado em entradas; `PurchaseService` cobre requisição → cotação → aprovação →
  seleção/pedido → recebimento parcial (`GR-####`) → conclusão com pagável único.
- **CRM comercial**: pipeline configurável por empresa, propostas versionadas com snapshot e
  conversão em venda, tabelas de preço, timeline de relacionamento e relatórios de conversão/
  previsão/desempenho.
- **Financeiro avançado**: baixa separa caixa do principal (desconto/juros/multa), rateios
  por centro de custo, DRE por centro, fluxo realizado/projetado e checklist de fechamento.
- **Design system**: tokens de tema/espaçamento/tipografia/cores semânticas, componentes
  reutilizáveis e `BaseScreen` com cabeçalho/divisória consistentes; contraste AA testado.
- **Privacidade**: sem rede obrigatória, sem telemetria, sem conta. A API local é opcional
  e vinculada a `127.0.0.1` por padrão; com usuários, exige Bearer token de sessão (ou token
  estático administrativo explícito `KORVETLIA_API_TOKEN`).
- **Extensibilidade**: `integrations/` mantém registro vazio (Connector Hub) — nenhuma
  integração é anunciada sem implementação testada.

## Camadas (responsabilidades)

| Camada | Onde | Responsável |
|---|---|---|
| Interface | `app/` | Telas Kivy, formulários, listas, tema esmeralda |
| Aplicação/casos de uso | `core/services/` | Transações, invariantes financeiras, relatórios |
| Domínio | `core/domain/` | Dinheiro, quantidades, validações puras |
| Cálculos | `core/calculations/` | Fórmulas documentadas e testadas (mesmas da planilha) |
| Persistência | `core/repositories/` | SQLite, migrações, backup, integridade, auditoria |
| Exportação | `core/exports/` | Dataset único e escritores ODS/XLSX/CSV/PDF/Markdown/JSON |
| Recursos | `core/paths.py` | Resolve assets/libraries/schema em código-fonte, wheel e PyInstaller |
| Planilha | `spreadsheet/` | Geração ODS/XLSX fiel ao esquema canônico |
| Testes | `tests/` | Domínio, financeiro, vendas/estoque, importação, planilha, API, segurança |


## Evolução v0.8.0 (esquema 11)

- **Campos personalizados:** `CustomFieldService` mantém definições por empresa/entidade
  (`custom_field_definitions`) e valores normalizados (`custom_field_values`), sempre
  validados contra o tipo e as opções; campos em uso não podem ser excluídos.
- **Atendimento:** `SupportService` registra chamados (`support_tickets`) e interações
  (`ticket_interactions`), controla prazos/status/satisfação e calcula indicadores reais.
- **Automações locais:** `AutomationService` avalia gatilhos declarativos sob demanda
  (`evaluate_all`), deduplica notificações por `dedupe_key` e registra cada execução em
  `automation_runs`; falha em uma regra não interrompe as demais.
- **Notificações e agenda:** notificações ficam no SQLite local (`notifications`); a agenda
  consolida atividades, tarefas, títulos, contratos e chamados por intervalo de datas.
- **Orçamento gerencial:** `financial_budgets` guarda o planejado por período/centro/categoria;
  `budget_vs_actual` compara com títulos a pagar reais (competência) e rateios existentes.
- **API local:** os novos módulos expõem endpoints REST que apenas delegam aos serviços,
  mantendo autenticação/RBAC e isolamento por empresa na camada de serviço.
- **Marca:** `BrandLogo` usa o asset versionado `assets/brand/optimized/logo-com-tipografia.png`
  com fallback textual quando o arquivo não está disponível.
