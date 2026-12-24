-- SPDX-License-Identifier: MIT
-- Korvetlia Community — migração 11 (v0.8.0): campos personalizados, atendimento,
-- automações locais, notificações e orçamento financeiro gerencial. Aditiva.
PRAGMA foreign_keys = ON;

CREATE TABLE custom_field_definitions (
  id TEXT PRIMARY KEY,
  company_id TEXT NOT NULL DEFAULT 'default',
  entity_type TEXT NOT NULL CHECK(entity_type IN ('party','product','opportunity','sale','purchase','project','contract','document','ticket')),
  key TEXT NOT NULL,
  name TEXT NOT NULL,
  field_type TEXT NOT NULL DEFAULT 'text' CHECK(field_type IN ('text','number','date','boolean','select')),
  options_json TEXT NOT NULL DEFAULT '[]',
  required INTEGER NOT NULL DEFAULT 0,
  active INTEGER NOT NULL DEFAULT 1,
  position INTEGER NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE(company_id, entity_type, key)
);
CREATE INDEX idx_custom_fields_company ON custom_field_definitions(company_id, entity_type);

CREATE TABLE custom_field_values (
  id TEXT PRIMARY KEY,
  company_id TEXT NOT NULL DEFAULT 'default',
  field_id TEXT NOT NULL REFERENCES custom_field_definitions(id) ON DELETE CASCADE,
  entity_type TEXT NOT NULL,
  entity_id TEXT NOT NULL,
  value TEXT NOT NULL DEFAULT '',
  updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE(field_id, entity_id)
);
CREATE INDEX idx_custom_values_entity ON custom_field_values(company_id, entity_type, entity_id);

CREATE TABLE support_tickets (
  id TEXT PRIMARY KEY,
  company_id TEXT NOT NULL DEFAULT 'default',
  number TEXT NOT NULL UNIQUE,
  party_id TEXT REFERENCES parties(id) ON DELETE SET NULL,
  subject TEXT NOT NULL,
  description TEXT NOT NULL DEFAULT '',
  category TEXT NOT NULL DEFAULT 'geral',
  priority TEXT NOT NULL DEFAULT 'medium' CHECK(priority IN ('low','medium','high','urgent')),
  status TEXT NOT NULL DEFAULT 'open' CHECK(status IN ('open','in_progress','waiting','resolved','closed','cancelled')),
  assignee_user_id TEXT REFERENCES users(id) ON DELETE SET NULL,
  due_date TEXT NOT NULL DEFAULT '',
  resolved_at TEXT NOT NULL DEFAULT '',
  closed_at TEXT NOT NULL DEFAULT '',
  satisfaction INTEGER NOT NULL DEFAULT 0 CHECK(satisfaction BETWEEN 0 AND 5),
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX idx_tickets_company_status ON support_tickets(company_id, status);
CREATE INDEX idx_tickets_party ON support_tickets(party_id);
CREATE INDEX idx_tickets_due ON support_tickets(company_id, due_date, status);

CREATE TABLE ticket_interactions (
  id TEXT PRIMARY KEY,
  ticket_id TEXT NOT NULL REFERENCES support_tickets(id) ON DELETE CASCADE,
  actor_user_id TEXT REFERENCES users(id) ON DELETE SET NULL,
  kind TEXT NOT NULL DEFAULT 'note' CHECK(kind IN ('note','reply','status','assignment','resolution')),
  message TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX idx_ticket_interactions_ticket ON ticket_interactions(ticket_id, created_at);

CREATE TABLE automation_rules (
  id TEXT PRIMARY KEY,
  company_id TEXT NOT NULL DEFAULT 'default',
  name TEXT NOT NULL,
  trigger_event TEXT NOT NULL CHECK(trigger_event IN ('overdue_financial_entries','upcoming_activities','expiring_contracts','low_stock','overdue_tickets')),
  conditions_json TEXT NOT NULL DEFAULT '{}',
  action_type TEXT NOT NULL DEFAULT 'notify' CHECK(action_type IN ('notify','create_activity')),
  action_config_json TEXT NOT NULL DEFAULT '{}',
  active INTEGER NOT NULL DEFAULT 1,
  last_run_at TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX idx_automation_rules_company ON automation_rules(company_id, trigger_event, active);

CREATE TABLE automation_runs (
  id TEXT PRIMARY KEY,
  company_id TEXT NOT NULL DEFAULT 'default',
  rule_id TEXT NOT NULL REFERENCES automation_rules(id) ON DELETE CASCADE,
  status TEXT NOT NULL CHECK(status IN ('success','skipped','failed')),
  summary TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX idx_automation_runs_rule ON automation_runs(rule_id, created_at);

CREATE TABLE notifications (
  id TEXT PRIMARY KEY,
  company_id TEXT NOT NULL DEFAULT 'default',
  user_id TEXT REFERENCES users(id) ON DELETE SET NULL,
  title TEXT NOT NULL,
  message TEXT NOT NULL DEFAULT '',
  kind TEXT NOT NULL DEFAULT 'info',
  entity_type TEXT NOT NULL DEFAULT '',
  entity_id TEXT NOT NULL DEFAULT '',
  dedupe_key TEXT NOT NULL DEFAULT '',
  read_at TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX idx_notifications_company ON notifications(company_id, read_at, created_at);
CREATE UNIQUE INDEX idx_notifications_dedupe ON notifications(company_id, dedupe_key) WHERE dedupe_key != '';

CREATE TABLE financial_budgets (
  id TEXT PRIMARY KEY,
  company_id TEXT NOT NULL DEFAULT 'default',
  period TEXT NOT NULL,
  cost_center_id TEXT NOT NULL DEFAULT '',
  category_id TEXT NOT NULL DEFAULT '',
  amount_cents INTEGER NOT NULL DEFAULT 0 CHECK(amount_cents >= 0),
  notes TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE(company_id, period, cost_center_id, category_id)
);
CREATE INDEX idx_financial_budgets_company ON financial_budgets(company_id, period);

INSERT INTO role_permissions(role_id, permission) VALUES
  ('role-manager', 'support:read'), ('role-manager', 'support:write'),
  ('role-manager', 'automation:read'), ('role-manager', 'automation:write'),
  ('role-manager', 'customfields:read'), ('role-manager', 'customfields:write'),
  ('role-operator', 'support:read'), ('role-operator', 'support:write'),
  ('role-operator', 'automation:read'), ('role-operator', 'automation:write'),
  ('role-operator', 'customfields:read'), ('role-operator', 'customfields:write'),
  ('role-viewer', 'support:read'), ('role-viewer', 'automation:read'), ('role-viewer', 'customfields:read')
ON CONFLICT DO NOTHING;

INSERT INTO meta(key, value) VALUES ('schema_version','11')
  ON CONFLICT(key) DO UPDATE SET value='11';
