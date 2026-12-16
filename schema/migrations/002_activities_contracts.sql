-- SPDX-License-Identifier: MIT
-- Korvetlia Community — migração 2: atividades CRM, contratos, formas de pagamento,
-- conciliação de movimentos e forma de pagamento dos lançamentos.
PRAGMA foreign_keys = ON;

CREATE TABLE activities (
  id TEXT PRIMARY KEY,
  party_id TEXT REFERENCES parties(id) ON DELETE CASCADE,
  kind TEXT NOT NULL DEFAULT 'note' CHECK(kind IN ('call','email','meeting','task','note','follow_up')),
  title TEXT NOT NULL,
  description TEXT NOT NULL DEFAULT '',
  due_date TEXT NOT NULL DEFAULT '',
  done INTEGER NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX idx_activities_party ON activities(party_id);
CREATE INDEX idx_activities_due ON activities(due_date, done);

CREATE TABLE contracts (
  id TEXT PRIMARY KEY,
  number TEXT NOT NULL UNIQUE,
  party_id TEXT REFERENCES parties(id),
  title TEXT NOT NULL,
  amount_cents INTEGER NOT NULL DEFAULT 0 CHECK(amount_cents >= 0),
  start_date TEXT NOT NULL DEFAULT '',
  end_date TEXT NOT NULL DEFAULT '',
  status TEXT NOT NULL DEFAULT 'active' CHECK(status IN ('active','ended','cancelled')),
  notes TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX idx_contracts_party ON contracts(party_id);
CREATE INDEX idx_contracts_status ON contracts(status, end_date);

CREATE TABLE payment_methods (
  id TEXT PRIMARY KEY,
  name TEXT NOT NULL UNIQUE,
  active INTEGER NOT NULL DEFAULT 1
);
INSERT OR IGNORE INTO payment_methods(id, name) VALUES
  ('pm-pix','Pix'), ('pm-boleto','Boleto'), ('pm-credit-card','Cartão de crédito'),
  ('pm-debit-card','Cartão de débito'), ('pm-cash','Dinheiro'), ('pm-transfer','Transferência');

ALTER TABLE cash_movements ADD COLUMN reconciled INTEGER NOT NULL DEFAULT 0;
ALTER TABLE financial_entries ADD COLUMN payment_method_id TEXT REFERENCES payment_methods(id);

INSERT INTO meta(key, value) VALUES ('schema_version','2')
  ON CONFLICT(key) DO UPDATE SET value='2';
