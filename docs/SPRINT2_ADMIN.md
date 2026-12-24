# Sprint 2 — Fundação administrativa, governança e permissões (2026-12-24)

> Estado: **implementado e validado** — 226 testes aprovados, Ruff/mypy/Bandit/pip-audit
> limpos, `python -m app.main --check` OK com **esquema 6**.

## 1. Banco de dados — migração 006

Arquivo: [`schema/migrations/006_admin_governance.sql`](../schema/migrations/006_admin_governance.sql)
(migração aditiva/compatível; dados existentes ficam na empresa `default` "Minha Empresa").

**Novas tabelas:**

| Tabela | Finalidade |
|---|---|
| `companies` | Empresas; `default` criada na migração para instalações antigas |
| `branches` | Filiais por empresa; código único por empresa quando informado |
| `departments` | Departamentos por empresa, filial opcional da mesma empresa |
| `org_units` | Unidades organizacionais hierárquicas (unidade/departamento/equipe/divisão), sem ciclos |
| `company_settings` | Configurações individuais chave/valor por empresa |
| `roles` | Perfis de acesso (Administrador, Gestor, Operador, Leitura semeados) |
| `role_permissions` | Permissões `módulo:operação`, `módulo:*` ou `*` |
| `users` | Usuários locais com hash PBKDF2-HMAC-SHA256, bloqueio e troca obrigatória |
| `user_sessions` | Sessões locais com hash SHA-256 do token, empresa ativa e expiração |

**Alterações:**

- `company_id` adicionado às tabelas de negócio (parties, contacts, opportunities, activities,
  contracts, products, stock_movements, stock_lots, sales, purchases, financial_accounts,
  financial_entries, cash_movements, categories, cost_centers, projects, documents);
  registros existentes recebem `default`.
- `cost_centers`, `sales_goals` e `financial_closings` foram reconstruídos preservando dados:
  nome de centro de custo único **por empresa**; metas e fechamentos com chave por empresa.
- `cost_centers` ganhou `code`, `description`, `branch_id`, `department_id`.
- `audit_log` ganhou `actor_user_id`, `actor_username`, `company_id`, `entry_hash`.
- Índices de isolamento por `company_id` para as tabelas de negócio.
- Triggers `trg_audit_no_update` e `trg_audit_no_delete` impedem alteração/exclusão acidental
  da auditoria (somente inserção).
- `core/embedded_data.py` regenerado; `schema/*.json` e `schema_version.json` em 6.

**Compatibilidade:** enquanto não houver usuários cadastrados, os serviços permanecem em
**modo compatibilidade** (sem bloquear instalações antigas). O primeiro administrador é criado
por `AuthService.bootstrap_admin` (ou `POST /auth/bootstrap` / tela Administração).

## 2. Segurança e autenticação local

Arquivo: [`core/domain/security.py`](../core/domain/security.py) e
[`core/services/auth_service.py`](../core/services/auth_service.py).

- **Senhas:** PBKDF2-HMAC-SHA256, 210.000 iterações, salt aleatório de 16 bytes, comparação
  em tempo constante (`hmac.compare_digest`), formato autodescritivo; política mínima de 8
  caracteres.
- **Login:** case-insensitive; mensagens genéricas para usuário inexistente/inativo; tempo
  nivelado com hash fictício; 5 tentativas falhas bloqueiam por 15 minutos; desbloqueio
  automático após o prazo; sucesso zera contadores.
- **Sessões:** token aleatório (`secrets.token_urlsafe(32)`) devolvido uma única vez; banco
  guarda apenas SHA-256; expiração padrão de 12 horas; `last_seen_at`; logout/revogação;
  desativação do usuário revoga sessões.
- **Troca e recuperação:** troca da própria senha exige senha atual e revoga sessões;
  reset administrativo define nova senha, desbloqueia, revoga sessões e marca
  `must_change_password`; último administrador ativo não pode ser desativado nem perder o papel.
- **Contexto de execução:** `ContextVar` para ator e empresa ativa; `AuthService.session_scope`
  (API/testes) e `activate_session` (UI) abrem o contexto; `require_permission` verifica
  autorização **no serviço** (não apenas na UI/API), relendo usuário ativo e permissões do papel.
- **Exceções:** `AuthenticationError` (HTTP 401) e `AuthorizationError` (HTTP 403), separadas
  de erros de validação (`ValueError` → HTTP 422).

### Permissões (módulo:operação)

Catálogo: `crm`, `catalog`, `sales`, `purchases`, `finance`, `projects`, `contracts`,
`documents`, `library`, `reports`, `data`, `audit`, `admin` — operações `read`/`write`,
`finance:close`, `data:export/import/backup`, `audit:read` e `admin:companies/branches/
departments/units/users/roles/settings`. Perfis semeados:

- **Administrador:** `*`.
- **Gestor:** leitura/escrita operacional, `finance:close`, relatórios, exportação/importação,
  auditoria (sem administração).
- **Operador:** leitura/escrita operacional, relatórios e exportação (sem fechamento,
  auditoria ou administração).
- **Leitura:** somente consultas + exportação.

Permissões são verificadas por decorador `@requires(...)` nos serviços de CRM, Catálogo/Estoque,
Vendas/Compras/Metas, Financeiro/DRE/Fechamento, Projetos, Contratos, Documentos, Biblioteca,
Dashboard/Relatórios e Importação/Exportação/Backup; administração em `AuthService` e
`OrganizationService`; auditoria em `AuditService`.

## 3. Estrutura organizacional e configurações

Arquivo: [`core/services/organization_service.py`](../core/services/organization_service.py).

- Empresas: criar/listar/atualizar (dados cadastrais, ativação; impede desativar a última
  empresa ativa). Filiais: código único por empresa. Departamentos: nome único por empresa,
  filial validada na mesma empresa. Unidades: hierarquia com validação de empresa e prevenção
  de ciclos; atualização.
- Configurações individuais: `set_company_setting`, `get_company_setting`,
  `list_company_settings`.
- Centro de custo integrado: `FinanceService.create_cost_center(name, code, description,
  branch_id, department_id)` e `list_cost_centers`, validando filial/departamento da empresa
  ativa; entradas financeiras validam o centro de custo da empresa ativa.
- **Empresa ativa:** armazenada na sessão (`user_sessions.company_id`); `switch_company`
  exige `*` ou `admin:companies`; a UI reativa o contexto e recria o shell; a API recebe o
  contexto por requisição.

## 4. Auditoria

Arquivo: [`core/services/audit_service.py`](../core/services/audit_service.py) e
`Database.audit`.

- Cada entrada registra entidade, identificador, ação, detalhes JSON, ator (`actor_user_id`,
  `actor_username`), empresa, data/hora UTC e `entry_hash` encadeado ao hash anterior.
- Triggers SQLite bloqueiam `UPDATE`/`DELETE` em `audit_log`.
- `AuditService.list_entries(entity, entity_id, action, actor, search, start_date, end_date,
  limit, offset)` com filtro padrão pela empresa ativa; `verify_chain()` recalcula a cadeia e
  aponta a primeira entrada adulterada.
- Operações críticas cobertas: login/falhas/logout/troca de senha/sessões, criação e alteração
  de usuários/papéis/empresas/estrutura, CRM, vendas/compras/metas, estoque/lotes, financeiro
  (baixas, estornos, transferências, fechamento/reabertura), projetos, contratos, documentos,
  importações/exportações.

## 5. Integração global e isolamento por empresa

- **Serviços:** `CrmService`, `CatalogService`, `SalesService`, `FinanceService`,
  `ContractService`, `ProjectService`, `DocumentService`, `DashboardService`,
  `ImportExportService` e `LibraryService` aplicam empresa ativa e permissões. Consultas e
  mutações usam `company_id`; operações cruzadas (cliente/produto/conta/centro de custo de
  outra empresa) são rejeitadas com `ValueError`.
- **Vendas/compras/financeiro:** validação de parte, conta financeira, centro de custo,
  vendedor e fornecedor pertencentes à empresa ativa; duplicidade de recebível/pagável por
  venda/compra verificada por empresa.
- **Metas e fechamento:** por empresa (chave composta); DRE e dashboard filtrados por empresa.
- **Documentos:** anexos isolados por empresa; validação de que a entidade vinculada pertence
  à empresa ativa.
- **Import/Export:** exportações diretas filtram `company_id`; importações gravam na empresa
  ativa e detectam duplicados apenas nela; backup/restauração exigem `data:backup`
  (administrador), pois cobrem o banco inteiro.
- **Escopo global intencional (não isolado por empresa):** biblioteca oficial de templates/kits
  e favoritos, formas de pagamento, papéis/permissões, empresas/filiais/unidades (administração),
  catálogo de usuários/sessões.
- **Unicidade global remanescente:** SKU de produto, nome de conta financeira e nome de
  categoria ainda têm restrição única global do esquema original; recomenda-se revisar em
  migração futura se duas empresas precisarem repetir esses códigos.

## 6. API REST local

- Middleware: modo compatibilidade sem usuários; com usuários, exige `Authorization: Bearer
  <token>` (ou `X-Korvetlia-Session`) exceto `/health`, `/auth/login`, `/auth/bootstrap`,
  `/openapi.json`, `/docs` e `/redoc`. Token estático `KORVETLIA_API_TOKEN` (cabeçalho
  `X-Korvetlia-Token`) continua suportado como bypass administrativo explícito.
- Códigos: 401 para sessão ausente/expirada/inválida, 403 para permissão negada, 422 para
  validação/regra de negócio.
- Endpoints adicionados:
  - `/auth/bootstrap`, `/auth/login`, `/auth/me`, `/auth/logout`, `/auth/switch-company`,
    `/auth/change-password`.
  - `/admin/companies` (GET/POST/GET id/PUT), `/admin/companies/{id}/settings` (GET/PUT/GET key),
    `/admin/companies/{id}/branches|departments|units` (GET/POST), `/admin/branches/{id}`,
    `/admin/units/{id}`.
  - `/admin/users` (GET/POST/GET/PUT), `/admin/users/{id}/activate|deactivate|reset-password|
    revoke-sessions`, `/admin/sessions` (GET/DELETE).
  - `/admin/roles` (GET/POST/GET permissions/PUT permissions/DELETE), `/admin/permissions`.
  - `/admin/audit` (filtros) e `/admin/audit/verify`.

## 7. Interface Kivy

- Nova tela de **login local** (`LoginScreen`) exibida quando há usuários e nenhuma sessão
  ativa; login ativa o contexto e abre o shell; logout/bloqueio retorna ao login.
- Nova tela **Administração** (`AdminScreen`, navegação Sistema → Administração) com o design
  system existente (`Card`, `SectionHeader`, `FieldRow`, `ButtonRow`, `message_label`):
  bootstrap do primeiro administrador, empresa ativa e troca, cadastro de empresas, filial,
  departamento, unidade, centro de custo, configurações por empresa, usuários (criar, ativar,
  desativar, redefinir senha, revogar sessões), perfis/permissões e auditoria (consulta e
  verificação da cadeia), além de sair.
- Painel trata ausência de permissão sem quebrar a tela; o shell exibe mensagem de erro se uma
  tela não puder ser aberta.

## 8. Evidências de testes (Sprint 2)

- `tests/test_sprint2_admin.py` (10 testes): migração v5→v6 preservando dados; hash/senha;
  bootstrap/login/sessões/contexto; bloqueio/expiração/reset/troca de senha; papéis,
  permissões e autorização nos serviços; usuário inativo/expiração/revogação; auditoria com
  ator, cadeia, imutabilidade e detecção de adulteração; estrutura organizacional,
  configurações e centro de custo; isolamento entre empresas em todos os módulos; nomes de
  centro de custo repetidos entre empresas e permissões granulares (fechamento e relatórios);
  navegação/rótulos administrativos.
- `tests/test_api_admin_sprint2.py` (4 testes): bootstrap/login/me/logout/proteção; endpoints
  administrativos e troca de empresa com isolamento; usuários/papéis/permissões/403 e reset;
  auditoria/verificação/403.
- Suíte completa: **226 passed**; migrações 1→6 verificadas (`test_integrity_v060` inclui
  esquema 5).
- `ruff check` / `ruff format --check` / `mypy` / `bandit` / `pip-audit` limpos.

## 9. Limitações e próximos passos

- `must_change_password` é registrado e há endpoint/troca de senha, mas a UI não força uma
  tela de troca no primeiro login (próxima melhoria de UX/segurança).
- Criptografia em repouso depende do sistema operacional; senhas e tokens são apenas hash,
  mas dados de negócio/documentos no SQLite não são cifrados pela aplicação.
- Unicidade global de SKU/conta/categoria permanece (ver seção 5).
- Próximo sprint: **Sprint 3 — compras avançadas e múltiplos depósitos**.
