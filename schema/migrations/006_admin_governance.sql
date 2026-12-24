-- SPDX-License-Identifier: MIT
-- Korvetlia Community — migração 6: fundação administrativa e governança.
-- Empresas/filiais/departamentos/unidades, usuários locais, papéis/permissões,
-- sessões, empresas ativas, configurações por empresa, auditoria com ator e
-- proteção contra alteração, isolamento por company_id nas tabelas de negócio.
-- Migração aditiva/compatível: dados existentes ficam na empresa "default".
PRAGMA foreign_keys = OFF;

CREATE TABLE companies (
  id TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  legal_name TEXT NOT NULL DEFAULT '',
  document TEXT NOT NULL DEFAULT '',
  email TEXT NOT NULL DEFAULT '',
  phone TEXT NOT NULL DEFAULT '',
  address TEXT NOT NULL DEFAULT '',
  city TEXT NOT NULL DEFAULT '',
  state TEXT NOT NULL DEFAULT '',
  zip_code TEXT NOT NULL DEFAULT '',
  country TEXT NOT NULL DEFAULT 'BR',
  active INTEGER NOT NULL DEFAULT 1,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
INSERT INTO companies(id, name, legal_name, country) VALUES ('default', 'Minha Empresa', '', 'BR');

CREATE TABLE branches (
  id TEXT PRIMARY KEY,
  company_id TEXT NOT NULL REFERENCES companies(id) ON DELETE CASCADE,
  name TEXT NOT NULL,
  code TEXT NOT NULL DEFAULT '',
  address TEXT NOT NULL DEFAULT '',
  city TEXT NOT NULL DEFAULT '',
  state TEXT NOT NULL DEFAULT '',
  active INTEGER NOT NULL DEFAULT 1,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX idx_branches_company ON branches(company_id);
CREATE UNIQUE INDEX idx_branches_company_code ON branches(company_id, code) WHERE code != '';

CREATE TABLE departments (
  id TEXT PRIMARY KEY,
  company_id TEXT NOT NULL REFERENCES companies(id) ON DELETE CASCADE,
  branch_id TEXT REFERENCES branches(id) ON DELETE SET NULL,
  name TEXT NOT NULL,
  manager TEXT NOT NULL DEFAULT '',
  active INTEGER NOT NULL DEFAULT 1,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX idx_departments_company ON departments(company_id);
CREATE INDEX idx_departments_branch ON departments(branch_id);

CREATE TABLE org_units (
  id TEXT PRIMARY KEY,
  company_id TEXT NOT NULL REFERENCES companies(id) ON DELETE CASCADE,
  branch_id TEXT REFERENCES branches(id) ON DELETE SET NULL,
  parent_id TEXT REFERENCES org_units(id) ON DELETE SET NULL,
  name TEXT NOT NULL,
  kind TEXT NOT NULL DEFAULT 'unit' CHECK(kind IN ('unit','department','team','division')),
  code TEXT NOT NULL DEFAULT '',
  active INTEGER NOT NULL DEFAULT 1,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX idx_org_units_company ON org_units(company_id);
CREATE INDEX idx_org_units_parent ON org_units(parent_id);

CREATE TABLE company_settings (
  company_id TEXT NOT NULL REFERENCES companies(id) ON DELETE CASCADE,
  key TEXT NOT NULL,
  value TEXT NOT NULL DEFAULT '',
  PRIMARY KEY(company_id, key)
);

CREATE TABLE roles (
  id TEXT PRIMARY KEY,
  name TEXT NOT NULL UNIQUE,
  description TEXT NOT NULL DEFAULT '',
  is_system INTEGER NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE role_permissions (
  role_id TEXT NOT NULL REFERENCES roles(id) ON DELETE CASCADE,
  permission TEXT NOT NULL,
  PRIMARY KEY(role_id, permission)
);

CREATE TABLE users (
  id TEXT PRIMARY KEY,
  username TEXT NOT NULL UNIQUE COLLATE NOCASE,
  name TEXT NOT NULL,
  email TEXT NOT NULL DEFAULT '',
  password_hash TEXT NOT NULL,
  role_id TEXT NOT NULL REFERENCES roles(id),
  company_id TEXT NOT NULL DEFAULT 'default' REFERENCES companies(id),
  active INTEGER NOT NULL DEFAULT 1,
  must_change_password INTEGER NOT NULL DEFAULT 0,
  failed_attempts INTEGER NOT NULL DEFAULT 0,
  locked_until TEXT NOT NULL DEFAULT '',
  last_login_at TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX idx_users_role ON users(role_id);
CREATE INDEX idx_users_company ON users(company_id);

CREATE TABLE user_sessions (
  id TEXT PRIMARY KEY,
  user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  token_hash TEXT NOT NULL UNIQUE,
  company_id TEXT NOT NULL DEFAULT 'default' REFERENCES companies(id),
  active INTEGER NOT NULL DEFAULT 1,
  expires_at TEXT NOT NULL,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  last_seen_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX idx_sessions_user ON user_sessions(user_id, active);
CREATE INDEX idx_sessions_company ON user_sessions(company_id);

INSERT INTO roles(id, name, description, is_system) VALUES
  ('role-admin', 'Administrador', 'Acesso total ao sistema', 1),
  ('role-manager', 'Gestor', 'Acesso operacional amplo, relatórios, auditoria e fechamento', 1),
  ('role-operator', 'Operador', 'Operação dos módulos de negócio e relatórios', 1),
  ('role-viewer', 'Leitura', 'Somente consulta e exportação', 1);

INSERT INTO role_permissions(role_id, permission) VALUES
  ('role-admin', '*'),
  ('role-manager', 'crm:read'), ('role-manager', 'crm:write'),
  ('role-manager', 'catalog:read'), ('role-manager', 'catalog:write'),
  ('role-manager', 'sales:read'), ('role-manager', 'sales:write'),
  ('role-manager', 'purchases:read'), ('role-manager', 'purchases:write'),
  ('role-manager', 'finance:read'), ('role-manager', 'finance:write'), ('role-manager', 'finance:close'),
  ('role-manager', 'projects:read'), ('role-manager', 'projects:write'),
  ('role-manager', 'contracts:read'), ('role-manager', 'contracts:write'),
  ('role-manager', 'documents:read'), ('role-manager', 'documents:write'),
  ('role-manager', 'library:read'), ('role-manager', 'library:write'),
  ('role-manager', 'reports:read'),
  ('role-manager', 'data:export'), ('role-manager', 'data:import'),
  ('role-manager', 'audit:read'),
  ('role-operator', 'crm:read'), ('role-operator', 'crm:write'),
  ('role-operator', 'catalog:read'), ('role-operator', 'catalog:write'),
  ('role-operator', 'sales:read'), ('role-operator', 'sales:write'),
  ('role-operator', 'purchases:read'), ('role-operator', 'purchases:write'),
  ('role-operator', 'finance:read'), ('role-operator', 'finance:write'),
  ('role-operator', 'projects:read'), ('role-operator', 'projects:write'),
  ('role-operator', 'contracts:read'), ('role-operator', 'contracts:write'),
  ('role-operator', 'documents:read'), ('role-operator', 'documents:write'),
  ('role-operator', 'library:read'), ('role-operator', 'library:write'),
  ('role-operator', 'reports:read'),
  ('role-operator', 'data:export'),
  ('role-viewer', 'crm:read'), ('role-viewer', 'catalog:read'),
  ('role-viewer', 'sales:read'), ('role-viewer', 'purchases:read'),
  ('role-viewer', 'finance:read'), ('role-viewer', 'projects:read'),
  ('role-viewer', 'contracts:read'), ('role-viewer', 'documents:read'),
  ('role-viewer', 'library:read'), ('role-viewer', 'reports:read'),
  ('role-viewer', 'data:export');

-- auditoria: ator, empresa e cadeia de integridade; imutabilidade acidental
ALTER TABLE audit_log ADD COLUMN actor_user_id TEXT NOT NULL DEFAULT '';
ALTER TABLE audit_log ADD COLUMN actor_username TEXT NOT NULL DEFAULT '';
ALTER TABLE audit_log ADD COLUMN company_id TEXT NOT NULL DEFAULT 'default';
ALTER TABLE audit_log ADD COLUMN entry_hash TEXT NOT NULL DEFAULT '';

-- isolamento por empresa nas tabelas de negócio (registros antigos -> 'default')
ALTER TABLE parties ADD COLUMN company_id TEXT NOT NULL DEFAULT 'default';
ALTER TABLE contacts ADD COLUMN company_id TEXT NOT NULL DEFAULT 'default';
ALTER TABLE opportunities ADD COLUMN company_id TEXT NOT NULL DEFAULT 'default';
ALTER TABLE activities ADD COLUMN company_id TEXT NOT NULL DEFAULT 'default';
ALTER TABLE contracts ADD COLUMN company_id TEXT NOT NULL DEFAULT 'default';
ALTER TABLE products ADD COLUMN company_id TEXT NOT NULL DEFAULT 'default';
ALTER TABLE stock_movements ADD COLUMN company_id TEXT NOT NULL DEFAULT 'default';
ALTER TABLE stock_lots ADD COLUMN company_id TEXT NOT NULL DEFAULT 'default';
ALTER TABLE sales ADD COLUMN company_id TEXT NOT NULL DEFAULT 'default';
ALTER TABLE purchases ADD COLUMN company_id TEXT NOT NULL DEFAULT 'default';
ALTER TABLE financial_accounts ADD COLUMN company_id TEXT NOT NULL DEFAULT 'default';
ALTER TABLE financial_entries ADD COLUMN company_id TEXT NOT NULL DEFAULT 'default';
ALTER TABLE cash_movements ADD COLUMN company_id TEXT NOT NULL DEFAULT 'default';
ALTER TABLE categories ADD COLUMN company_id TEXT NOT NULL DEFAULT 'default';
CREATE TABLE cost_centers_v6 (
  id TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  active INTEGER NOT NULL DEFAULT 1,
  company_id TEXT NOT NULL DEFAULT 'default',
  code TEXT NOT NULL DEFAULT '',
  description TEXT NOT NULL DEFAULT '',
  branch_id TEXT REFERENCES branches(id) ON DELETE SET NULL,
  department_id TEXT REFERENCES departments(id) ON DELETE SET NULL,
  UNIQUE(company_id, name)
);
INSERT INTO cost_centers_v6(id, name, active, company_id)
  SELECT id, name, active, 'default' FROM cost_centers;
DROP TABLE cost_centers;
ALTER TABLE cost_centers_v6 RENAME TO cost_centers;
ALTER TABLE projects ADD COLUMN company_id TEXT NOT NULL DEFAULT 'default';
ALTER TABLE documents ADD COLUMN company_id TEXT NOT NULL DEFAULT 'default';

-- metas e fechamentos passam a ser por empresa (recriação preservando dados v5)
CREATE TABLE sales_goals_v6 (
  id TEXT PRIMARY KEY,
  company_id TEXT NOT NULL DEFAULT 'default',
  period TEXT NOT NULL,
  seller_party_id TEXT NOT NULL DEFAULT '',
  target_cents INTEGER NOT NULL CHECK(target_cents >= 0),
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE(company_id, period, seller_party_id)
);
INSERT INTO sales_goals_v6(id, company_id, period, seller_party_id, target_cents, created_at, updated_at)
  SELECT id, 'default', period, seller_party_id, target_cents, created_at, updated_at FROM sales_goals;
DROP TABLE sales_goals;
ALTER TABLE sales_goals_v6 RENAME TO sales_goals;
CREATE INDEX idx_sales_goals_company ON sales_goals(company_id, period);

CREATE TABLE financial_closings_v6 (
  company_id TEXT NOT NULL DEFAULT 'default',
  period TEXT NOT NULL,
  closed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  notes TEXT NOT NULL DEFAULT '',
  PRIMARY KEY(company_id, period)
);
INSERT INTO financial_closings_v6(company_id, period, closed_at, notes)
  SELECT 'default', period, closed_at, notes FROM financial_closings;
DROP TABLE financial_closings;
ALTER TABLE financial_closings_v6 RENAME TO financial_closings;

-- índices de isolamento/consulta
CREATE INDEX idx_parties_company ON parties(company_id);
CREATE INDEX idx_contacts_company ON contacts(company_id);
CREATE INDEX idx_opportunities_company ON opportunities(company_id);
CREATE INDEX idx_activities_company ON activities(company_id);
CREATE INDEX idx_contracts_company ON contracts(company_id);
CREATE INDEX idx_products_company ON products(company_id);
CREATE INDEX idx_stock_movements_company ON stock_movements(company_id);
CREATE INDEX idx_stock_lots_company ON stock_lots(company_id);
CREATE INDEX idx_sales_company ON sales(company_id);
CREATE INDEX idx_purchases_company ON purchases(company_id);
CREATE INDEX idx_fin_accounts_company ON financial_accounts(company_id);
CREATE INDEX idx_fin_entries_company ON financial_entries(company_id);
CREATE INDEX idx_cash_movements_company ON cash_movements(company_id);
CREATE INDEX idx_categories_company ON categories(company_id);
CREATE INDEX idx_cost_centers_company ON cost_centers(company_id);
CREATE INDEX idx_projects_company ON projects(company_id);
CREATE INDEX idx_documents_company ON documents(company_id);

-- trilha de auditoria somente inserção (proteção contra adulteração acidental)
CREATE TRIGGER trg_audit_no_update BEFORE UPDATE ON audit_log
BEGIN
  SELECT RAISE(ABORT, 'audit_log é somente inserção');
END;
CREATE TRIGGER trg_audit_no_delete BEFORE DELETE ON audit_log
BEGIN
  SELECT RAISE(ABORT, 'audit_log é somente inserção');
END;

PRAGMA foreign_keys = ON;

INSERT INTO meta(key, value) VALUES ('schema_version','6')
  ON CONFLICT(key) DO UPDATE SET value='6';
