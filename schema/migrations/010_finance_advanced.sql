-- SPDX-License-Identifier: MIT
-- Korvetlia Community — migração 10: financeiro avançado.
-- Baixas com desconto/juros/multa (principal aplicado separado do caixa),
-- ajustes auditáveis, rateio por centro de custo e relatórios gerenciais.
PRAGMA foreign_keys = ON;

ALTER TABLE cash_movements ADD COLUMN principal_cents INTEGER NOT NULL DEFAULT 0;

CREATE TABLE settlement_adjustments (
  id TEXT PRIMARY KEY,
  company_id TEXT NOT NULL DEFAULT 'default',
  entry_id TEXT NOT NULL REFERENCES financial_entries(id),
  movement_id TEXT NOT NULL REFERENCES cash_movements(id),
  discount_cents INTEGER NOT NULL DEFAULT 0 CHECK(discount_cents >= 0),
  interest_cents INTEGER NOT NULL DEFAULT 0 CHECK(interest_cents >= 0),
  fine_cents INTEGER NOT NULL DEFAULT 0 CHECK(fine_cents >= 0),
  principal_cents INTEGER NOT NULL CHECK(principal_cents > 0),
  reversed INTEGER NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX idx_settlement_adjustments_entry ON settlement_adjustments(entry_id);
CREATE INDEX idx_settlement_adjustments_movement ON settlement_adjustments(movement_id);
CREATE INDEX idx_settlement_adjustments_company ON settlement_adjustments(company_id, created_at);

CREATE TABLE entry_allocations (
  id TEXT PRIMARY KEY,
  company_id TEXT NOT NULL DEFAULT 'default',
  entry_id TEXT NOT NULL REFERENCES financial_entries(id) ON DELETE CASCADE,
  cost_center_id TEXT NOT NULL REFERENCES cost_centers(id),
  amount_cents INTEGER NOT NULL CHECK(amount_cents > 0),
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE(entry_id, cost_center_id)
);
CREATE INDEX idx_entry_allocations_entry ON entry_allocations(entry_id);
CREATE INDEX idx_entry_allocations_company ON entry_allocations(company_id, cost_center_id);

INSERT INTO meta(key, value) VALUES ('schema_version','10')
  ON CONFLICT(key) DO UPDATE SET value='10';
