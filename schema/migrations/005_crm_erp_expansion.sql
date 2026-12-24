-- SPDX-License-Identifier: MIT
-- Korvetlia Community — migração 5: histórico do pipeline, lotes de estoque,
-- documentos anexos, metas de vendas, fechamento financeiro, conversão de
-- orçamento, campos operacionais de produto/tarefa e índices de desempenho.
-- Migração aditiva: nenhum dado existente é alterado ou removido.
PRAGMA foreign_keys = ON;

CREATE TABLE opportunity_history (
  id TEXT PRIMARY KEY,
  opportunity_id TEXT NOT NULL REFERENCES opportunities(id) ON DELETE CASCADE,
  from_stage TEXT NOT NULL DEFAULT '',
  to_stage TEXT NOT NULL,
  changed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX idx_opp_history_opp ON opportunity_history(opportunity_id, changed_at);

CREATE TABLE stock_lots (
  id TEXT PRIMARY KEY,
  product_id TEXT NOT NULL REFERENCES products(id) ON DELETE CASCADE,
  lot_code TEXT NOT NULL DEFAULT '',
  expires_on TEXT NOT NULL DEFAULT '',
  location TEXT NOT NULL DEFAULT '',
  qty_milli INTEGER NOT NULL DEFAULT 0 CHECK(qty_milli >= 0),
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX idx_stock_lots_product ON stock_lots(product_id);
CREATE INDEX idx_stock_lots_expiry ON stock_lots(expires_on, qty_milli);

CREATE TABLE documents (
  id TEXT PRIMARY KEY,
  entity_type TEXT NOT NULL DEFAULT 'other',
  entity_id TEXT NOT NULL DEFAULT '',
  title TEXT NOT NULL,
  filename TEXT NOT NULL DEFAULT '',
  mime TEXT NOT NULL DEFAULT 'application/octet-stream',
  sha256 TEXT NOT NULL DEFAULT '',
  size_bytes INTEGER NOT NULL DEFAULT 0 CHECK(size_bytes >= 0),
  content BLOB NOT NULL,
  notes TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX idx_documents_entity ON documents(entity_type, entity_id);
CREATE INDEX idx_documents_title ON documents(title);

CREATE TABLE sales_goals (
  id TEXT PRIMARY KEY,
  period TEXT NOT NULL,
  seller_party_id TEXT NOT NULL DEFAULT '',
  target_cents INTEGER NOT NULL CHECK(target_cents >= 0),
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE(period, seller_party_id)
);

CREATE TABLE financial_closings (
  period TEXT PRIMARY KEY,
  closed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  notes TEXT NOT NULL DEFAULT ''
);

ALTER TABLE products ADD COLUMN max_stock_milli INTEGER NOT NULL DEFAULT 0;
ALTER TABLE products ADD COLUMN location TEXT NOT NULL DEFAULT '';
ALTER TABLE products ADD COLUMN barcode TEXT NOT NULL DEFAULT '';

ALTER TABLE project_tasks ADD COLUMN priority TEXT NOT NULL DEFAULT 'medium'
  CHECK(priority IN ('low','medium','high','urgent'));
ALTER TABLE project_tasks ADD COLUMN parent_task_id TEXT REFERENCES project_tasks(id) ON DELETE CASCADE;
ALTER TABLE project_tasks ADD COLUMN completed_at TEXT NOT NULL DEFAULT '';
ALTER TABLE project_tasks ADD COLUMN notes TEXT NOT NULL DEFAULT '';

ALTER TABLE sales ADD COLUMN converted_to_id TEXT NOT NULL DEFAULT '';

CREATE INDEX idx_contacts_party ON contacts(party_id);
CREATE INDEX idx_sale_items_sale ON sale_items(sale_id);
CREATE INDEX idx_sale_items_product ON sale_items(product_id);
CREATE INDEX idx_purchase_items_purchase ON purchase_items(purchase_id);
CREATE INDEX idx_purchase_items_product ON purchase_items(product_id);
CREATE INDEX idx_stock_ref ON stock_movements(ref_type, ref_id);
CREATE INDEX idx_fin_sale ON financial_entries(sale_id);
CREATE INDEX idx_fin_purchase ON financial_entries(purchase_id);
CREATE INDEX idx_fin_competence ON financial_entries(competence_date, direction);
CREATE INDEX idx_cash_entry ON cash_movements(financial_entry_id);
CREATE INDEX idx_cash_date ON cash_movements(occurred_date);
CREATE INDEX idx_opportunities_party ON opportunities(party_id);
CREATE INDEX idx_sales_competence ON sales(competence_date, kind, status);
CREATE INDEX idx_tasks_parent ON project_tasks(parent_task_id);

INSERT INTO meta(key, value) VALUES ('schema_version','5')
  ON CONFLICT(key) DO UPDATE SET value='5';
