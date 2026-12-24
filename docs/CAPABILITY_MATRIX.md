# Matriz de capacidades — Korvetlia Community

Atualizado em **2026-12-24** (v0.8.0 em desenvolvimento, schema 11). Cada linha reflete
apenas código, banco, permissões e testes presentes neste repositório.

| Capacidade | Estado | Evidência principal |
|---|---|---|
| Empresas, filiais, departamentos, unidades, centros de custo | Implementado | `OrganizationService`, migrações 6–10, testes Sprint 2 |
| Usuários, papéis, permissões, sessões, auditoria encadeada | Implementado | `AuthService`, `AuditService`, RBAC por `módulo:operação` |
| CRM: clientes, fornecedores, leads, contatos, pipeline e histórico | Implementado | `CrmService`, `opportunity_history`, previsão ponderada |
| Campos personalizados por entidade e empresa | Implementado (v0.8.0) | `CustomFieldService`, migração 11, API e testes |
| Atendimento: chamados, interações, prazos, satisfação e indicadores | Implementado (v0.8.0) | `SupportService`, `support_tickets`, `ticket_interactions` |
| Automações locais, notificações offline e deduplicação | Implementado (v0.8.0) | `AutomationService`, `automation_rules`, `notifications` |
| Agenda integrada (atividades, tarefas, títulos, contratos, chamados) | Implementado (v0.8.0) | `AutomationService.agenda`, endpoint `/agenda` |
| Orçamento financeiro gerencial e planejado × realizado | Implementado (v0.8.0) | `FinanceService.set_budget/budget_vs_actual`, `financial_budgets` |
| Orçamentos, pedidos, vendas, conversão e metas | Implementado | `SalesService`, `convert_sale`, `sales_goals` |
| Tabelas de preço e propostas versionadas com PDF | Implementado | `PriceTableService`, `ProposalService` |
| Compras, cotações, requisições, recebimento parcial e depósitos | Implementado | `PurchaseService`, migrações 7–9 |
| Estoque, lotes, validade, inventário e valorização | Implementado | `CatalogService`, `stock_lots` |
| Financeiro: AP/AR, baixas, estornos, recorrências, rateios, DRE, fechamento | Implementado | `FinanceService`, migrações 7–10 |
| Projetos, tarefas, subtarefas e prioridade | Implementado | `ProjectService` |
| Contratos, documentos e biblioteca de templates/kits | Implementado | `ContractService`, `DocumentService`, `LibraryService` |
| Backup/restauração, importação/exportação ODS/XLSX/CSV | Implementado | `ImportExportService`, `Database.backup/restore_backup` |
| API REST local opcional com autenticação e RBAC | Implementado | `api/app.py`, testes de API |
| Interface Kivy global (telas, temas, acessibilidade, responsividade) | Implementado | `app/`, scripts de auditoria de UI |
| Distribuição multiplataforma | Publicado v0.7.0; v0.8.0 em validação | `docs/PLATFORM_SUPPORT_MATRIX.md`, workflows |

## Regra de atualização

Uma capacidade só é marcada como **Implementado** quando possui persistência, serviço com
validações e permissões, integração de interface/API quando aplicável, testes automatizados
e documentação correspondente.
