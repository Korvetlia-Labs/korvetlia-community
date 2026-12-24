-- SPDX-License-Identifier: MIT
-- Korvetlia Community — migração 9: CRM comercial completo.
-- Pipeline configurável (etapas/probabilidades/ganho/perda), responsáveis e motivo de perda
-- em oportunidades, histórico com motivo, atividades com responsável/prioridade/lembrete,
-- tabelas de preço, propostas versionadas e vínculos com vendas/contratos.
PRAGMA foreign_keys = OFF;

CREATE TABLE pipeline_stages (
  id TEXT PRIMARY KEY,
  company_id TEXT NOT NULL DEFAULT 'default',
  code TEXT NOT NULL,
  name TEXT NOT NULL,
  probability INTEGER NOT NULL DEFAULT 0 CHECK(probability BETWEEN 0 AND 100),
  position INTEGER NOT NULL DEFAULT 0,
  is_won INTEGER NOT NULL DEFAULT 0,
  is_lost INTEGER NOT NULL DEFAULT 0,
  active INTEGER NOT NULL DEFAULT 1,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE(company_id, code),
  UNIQUE(company_id, name)
);
CREATE INDEX idx_pipeline_stages_company ON pipeline_stages(company_id, position);

INSERT INTO pipeline_stages(id, company_id, code, name, probability, position, is_won, is_lost)
  SELECT 'stage-' || c.id || '-qualification', c.id, 'qualification', 'Qualificação', 20, 1, 0, 0 FROM companies c;
INSERT INTO pipeline_stages(id, company_id, code, name, probability, position, is_won, is_lost)
  SELECT 'stage-' || c.id || '-proposal', c.id, 'proposal', 'Proposta', 40, 2, 0, 0 FROM companies c;
INSERT INTO pipeline_stages(id, company_id, code, name, probability, position, is_won, is_lost)
  SELECT 'stage-' || c.id || '-negotiation', c.id, 'negotiation', 'Negociação', 60, 3, 0, 0 FROM companies c;
INSERT INTO pipeline_stages(id, company_id, code, name, probability, position, is_won, is_lost)
  SELECT 'stage-' || c.id || '-won', c.id, 'won', 'Ganho', 100, 4, 1, 0 FROM companies c;
INSERT INTO pipeline_stages(id, company_id, code, name, probability, position, is_won, is_lost)
  SELECT 'stage-' || c.id || '-lost', c.id, 'lost', 'Perdido', 0, 5, 0, 1 FROM companies c;

CREATE TABLE opportunities_v9 (
  id TEXT PRIMARY KEY,
  party_id TEXT REFERENCES parties(id),
  title TEXT NOT NULL,
  stage TEXT NOT NULL DEFAULT 'qualification',
  value_cents INTEGER NOT NULL DEFAULT 0,
  probability INTEGER NOT NULL DEFAULT 0 CHECK(probability BETWEEN 0 AND 100),
  expected_close_date TEXT NOT NULL DEFAULT '',
  source TEXT NOT NULL DEFAULT '',
  status TEXT NOT NULL DEFAULT 'open' CHECK(status IN ('open','won','lost')),
  notes TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  company_id TEXT NOT NULL DEFAULT 'default',
  owner_user_id TEXT REFERENCES users(id) ON DELETE SET NULL,
  owner_name TEXT NOT NULL DEFAULT '',
  lost_reason TEXT NOT NULL DEFAULT ''
);
INSERT INTO opportunities_v9(id, party_id, title, stage, value_cents, probability, expected_close_date,
  source, status, notes, created_at, updated_at, company_id)
  SELECT id, party_id, title, stage, value_cents, probability, expected_close_date,
    source, status, notes, created_at, updated_at, company_id FROM opportunities;
DROP TABLE opportunities;
ALTER TABLE opportunities_v9 RENAME TO opportunities;
CREATE INDEX idx_opportunities_stage ON opportunities(stage, status);
CREATE INDEX idx_opportunities_company ON opportunities(company_id);
CREATE INDEX idx_opportunities_party ON opportunities(party_id);
CREATE INDEX idx_opportunities_owner ON opportunities(owner_user_id);

ALTER TABLE opportunity_history ADD COLUMN reason TEXT NOT NULL DEFAULT '';

ALTER TABLE activities ADD COLUMN assigned_user_id TEXT REFERENCES users(id) ON DELETE SET NULL;
ALTER TABLE activities ADD COLUMN priority TEXT NOT NULL DEFAULT 'medium'
  CHECK(priority IN ('low','medium','high','urgent'));
ALTER TABLE activities ADD COLUMN remind_at TEXT NOT NULL DEFAULT '';
ALTER TABLE activities ADD COLUMN completed_at TEXT NOT NULL DEFAULT '';
CREATE INDEX idx_activities_assigned ON activities(assigned_user_id, done);

ALTER TABLE sales ADD COLUMN opportunity_id TEXT REFERENCES opportunities(id);
ALTER TABLE sales ADD COLUMN price_table_id TEXT NOT NULL DEFAULT '';
ALTER TABLE contracts ADD COLUMN sale_id TEXT REFERENCES sales(id);

CREATE TABLE price_tables (
  id TEXT PRIMARY KEY,
  company_id TEXT NOT NULL DEFAULT 'default',
  name TEXT NOT NULL,
  description TEXT NOT NULL DEFAULT '',
  default_discount_pct_x100 INTEGER NOT NULL DEFAULT 0 CHECK(default_discount_pct_x100 BETWEEN 0 AND 10000),
  active INTEGER NOT NULL DEFAULT 1,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE(company_id, name)
);
CREATE INDEX idx_price_tables_company ON price_tables(company_id, active);

CREATE TABLE price_table_items (
  id TEXT PRIMARY KEY,
  price_table_id TEXT NOT NULL REFERENCES price_tables(id) ON DELETE CASCADE,
  product_id TEXT NOT NULL REFERENCES products(id),
  price_cents INTEGER NOT NULL CHECK(price_cents >= 0),
  discount_pct_x100 INTEGER NOT NULL DEFAULT 0 CHECK(discount_pct_x100 BETWEEN 0 AND 10000),
  UNIQUE(price_table_id, product_id)
);
CREATE INDEX idx_price_table_items_table ON price_table_items(price_table_id);

CREATE TABLE proposals (
  id TEXT PRIMARY KEY,
  company_id TEXT NOT NULL DEFAULT 'default',
  number TEXT NOT NULL UNIQUE,
  opportunity_id TEXT REFERENCES opportunities(id) ON DELETE SET NULL,
  party_id TEXT REFERENCES parties(id),
  title TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'draft'
    CHECK(status IN ('draft','sent','accepted','rejected','expired','cancelled')),
  version INTEGER NOT NULL DEFAULT 1,
  valid_until TEXT NOT NULL DEFAULT '',
  total_cents INTEGER NOT NULL DEFAULT 0 CHECK(total_cents >= 0),
  discount_cents INTEGER NOT NULL DEFAULT 0 CHECK(discount_cents >= 0),
  seller_party_id TEXT REFERENCES parties(id),
  commission_pct_x100 INTEGER NOT NULL DEFAULT 0 CHECK(commission_pct_x100 >= 0),
  price_table_id TEXT NOT NULL DEFAULT '',
  notes TEXT NOT NULL DEFAULT '',
  sale_id TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX idx_proposals_company ON proposals(company_id, status);
CREATE INDEX idx_proposals_party ON proposals(party_id);
CREATE INDEX idx_proposals_opportunity ON proposals(opportunity_id);

CREATE TABLE proposal_items (
  id TEXT PRIMARY KEY,
  proposal_id TEXT NOT NULL REFERENCES proposals(id) ON DELETE CASCADE,
  product_id TEXT REFERENCES products(id),
  description TEXT NOT NULL DEFAULT '',
  qty_milli INTEGER NOT NULL CHECK(qty_milli > 0),
  unit_price_cents INTEGER NOT NULL DEFAULT 0 CHECK(unit_price_cents >= 0),
  discount_cents INTEGER NOT NULL DEFAULT 0 CHECK(discount_cents >= 0),
  line_total_cents INTEGER NOT NULL DEFAULT 0 CHECK(line_total_cents >= 0)
);
CREATE INDEX idx_proposal_items_proposal ON proposal_items(proposal_id);

CREATE TABLE proposal_versions (
  id TEXT PRIMARY KEY,
  proposal_id TEXT NOT NULL REFERENCES proposals(id) ON DELETE CASCADE,
  version INTEGER NOT NULL,
  snapshot_json TEXT NOT NULL,
  total_cents INTEGER NOT NULL DEFAULT 0,
  valid_until TEXT NOT NULL DEFAULT '',
  notes TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE(proposal_id, version)
);
CREATE INDEX idx_proposal_versions_proposal ON proposal_versions(proposal_id, version);

PRAGMA foreign_keys = ON;

INSERT INTO meta(key, value) VALUES ('schema_version','9')
  ON CONFLICT(key) DO UPDATE SET value='9';
