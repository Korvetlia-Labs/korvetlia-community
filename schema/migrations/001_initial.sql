-- SPDX-License-Identifier: MIT
-- Korvetlia Community — migração inicial (schema_version 1)
-- Valores monetários: INTEGER em centavos (BRL). Quantidades: INTEGER em milésimos de unidade.
PRAGMA foreign_keys = ON;

CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);

CREATE TABLE categories (
  id TEXT PRIMARY KEY, kind TEXT NOT NULL CHECK(kind IN ('party','product','financial')),
  name TEXT NOT NULL, active INTEGER NOT NULL DEFAULT 1,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, UNIQUE(kind, name));

CREATE TABLE cost_centers (
  id TEXT PRIMARY KEY, name TEXT NOT NULL UNIQUE, active INTEGER NOT NULL DEFAULT 1);

CREATE TABLE financial_accounts (
  id TEXT PRIMARY KEY, name TEXT NOT NULL UNIQUE, kind TEXT NOT NULL DEFAULT 'bank',
  opening_balance_cents INTEGER NOT NULL DEFAULT 0, active INTEGER NOT NULL DEFAULT 1);

CREATE TABLE parties (
  id TEXT PRIMARY KEY, kind TEXT NOT NULL DEFAULT 'customer'
    CHECK(kind IN ('customer','supplier','partner','lead','company','person')),
  name TEXT NOT NULL, document TEXT NOT NULL DEFAULT '', email TEXT NOT NULL DEFAULT '',
  phone TEXT NOT NULL DEFAULT '', address TEXT NOT NULL DEFAULT '', city TEXT NOT NULL DEFAULT '',
  state TEXT NOT NULL DEFAULT '', zip_code TEXT NOT NULL DEFAULT '', country TEXT NOT NULL DEFAULT 'BR',
  origin TEXT NOT NULL DEFAULT '', category_id TEXT REFERENCES categories(id),
  tags TEXT NOT NULL DEFAULT '', notes TEXT NOT NULL DEFAULT '',
  archived INTEGER NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);

CREATE TABLE contacts (
  id TEXT PRIMARY KEY, party_id TEXT NOT NULL REFERENCES parties(id) ON DELETE CASCADE,
  name TEXT NOT NULL, role TEXT NOT NULL DEFAULT '', email TEXT NOT NULL DEFAULT '',
  phone TEXT NOT NULL DEFAULT '', notes TEXT NOT NULL DEFAULT '');

CREATE TABLE opportunities (
  id TEXT PRIMARY KEY, party_id TEXT REFERENCES parties(id),
  title TEXT NOT NULL, stage TEXT NOT NULL DEFAULT 'qualification',
  value_cents INTEGER NOT NULL DEFAULT 0,
  probability INTEGER NOT NULL DEFAULT 0 CHECK(probability BETWEEN 0 AND 100),
  expected_close_date TEXT NOT NULL DEFAULT '', source TEXT NOT NULL DEFAULT '',
  status TEXT NOT NULL DEFAULT 'open' CHECK(status IN ('open','won','lost')),
  notes TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);

CREATE TABLE products (
  id TEXT PRIMARY KEY, sku TEXT NOT NULL UNIQUE, name TEXT NOT NULL,
  kind TEXT NOT NULL DEFAULT 'product' CHECK(kind IN ('product','service')),
  category_id TEXT REFERENCES categories(id), unit TEXT NOT NULL DEFAULT 'un',
  price_cents INTEGER NOT NULL DEFAULT 0, cost_cents INTEGER NOT NULL DEFAULT 0,
  stock_milli INTEGER NOT NULL DEFAULT 0, min_stock_milli INTEGER NOT NULL DEFAULT 0,
  active INTEGER NOT NULL DEFAULT 1, description TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);

CREATE TABLE stock_movements (
  id TEXT PRIMARY KEY, product_id TEXT NOT NULL REFERENCES products(id),
  kind TEXT NOT NULL CHECK(kind IN ('in','out','adjust')),
  qty_milli INTEGER NOT NULL, unit_cost_cents INTEGER NOT NULL DEFAULT 0,
  ref_type TEXT NOT NULL DEFAULT '', ref_id TEXT NOT NULL DEFAULT '', notes TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);

CREATE TABLE sales (
  id TEXT PRIMARY KEY, number TEXT NOT NULL UNIQUE,
  kind TEXT NOT NULL DEFAULT 'sale' CHECK(kind IN ('quote','order','service_order','sale')),
  party_id TEXT REFERENCES parties(id), status TEXT NOT NULL DEFAULT 'draft'
    CHECK(status IN ('draft','confirmed','paid','cancelled')),
  competence_date TEXT NOT NULL DEFAULT CURRENT_DATE,
  discount_cents INTEGER NOT NULL DEFAULT 0, total_cents INTEGER NOT NULL DEFAULT 0,
  notes TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);

CREATE TABLE sale_items (
  id TEXT PRIMARY KEY, sale_id TEXT NOT NULL REFERENCES sales(id) ON DELETE CASCADE,
  product_id TEXT REFERENCES products(id), description TEXT NOT NULL DEFAULT '',
  qty_milli INTEGER NOT NULL DEFAULT 1000, unit_price_cents INTEGER NOT NULL DEFAULT 0,
  discount_cents INTEGER NOT NULL DEFAULT 0, line_total_cents INTEGER NOT NULL DEFAULT 0);

CREATE TABLE purchases (
  id TEXT PRIMARY KEY, number TEXT NOT NULL UNIQUE,
  supplier_party_id TEXT REFERENCES parties(id), status TEXT NOT NULL DEFAULT 'draft'
    CHECK(status IN ('draft','confirmed','cancelled')),
  competence_date TEXT NOT NULL DEFAULT CURRENT_DATE,
  discount_cents INTEGER NOT NULL DEFAULT 0, total_cents INTEGER NOT NULL DEFAULT 0,
  notes TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);

CREATE TABLE purchase_items (
  id TEXT PRIMARY KEY, purchase_id TEXT NOT NULL REFERENCES purchases(id) ON DELETE CASCADE,
  product_id TEXT REFERENCES products(id), description TEXT NOT NULL DEFAULT '',
  qty_milli INTEGER NOT NULL DEFAULT 1000, unit_cost_cents INTEGER NOT NULL DEFAULT 0,
  line_total_cents INTEGER NOT NULL DEFAULT 0);

CREATE TABLE financial_entries (
  id TEXT PRIMARY KEY, number TEXT NOT NULL UNIQUE,
  direction TEXT NOT NULL CHECK(direction IN ('receivable','payable')),
  party_id TEXT REFERENCES parties(id), category_id TEXT REFERENCES categories(id),
  cost_center_id TEXT REFERENCES cost_centers(id), account_id TEXT REFERENCES financial_accounts(id),
  description TEXT NOT NULL DEFAULT '', amount_cents INTEGER NOT NULL CHECK(amount_cents > 0),
  paid_cents INTEGER NOT NULL DEFAULT 0 CHECK(paid_cents >= 0),
  due_date TEXT NOT NULL DEFAULT '', competence_date TEXT NOT NULL DEFAULT CURRENT_DATE,
  status TEXT NOT NULL DEFAULT 'pending' CHECK(status IN ('pending','partial','paid','cancelled')),
  sale_id TEXT REFERENCES sales(id), purchase_id TEXT REFERENCES purchases(id),
  installment_index INTEGER NOT NULL DEFAULT 0, installment_total INTEGER NOT NULL DEFAULT 0,
  recurrence_group TEXT NOT NULL DEFAULT '', notes TEXT NOT NULL DEFAULT '',
  reverses_entry_id TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CHECK(paid_cents <= amount_cents));

CREATE TABLE cash_movements (
  id TEXT PRIMARY KEY, financial_entry_id TEXT REFERENCES financial_entries(id),
  account_id TEXT NOT NULL REFERENCES financial_accounts(id),
  kind TEXT NOT NULL CHECK(kind IN ('receipt','payment','transfer_in','transfer_out','reversal_receipt','reversal_payment','opening')),
  amount_cents INTEGER NOT NULL CHECK(amount_cents > 0), occurred_date TEXT NOT NULL DEFAULT CURRENT_DATE,
  description TEXT NOT NULL DEFAULT '', transfer_group TEXT NOT NULL DEFAULT '',
  reverses_movement_id TEXT NOT NULL DEFAULT '', reversed INTEGER NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);

CREATE TABLE audit_log (
  id TEXT PRIMARY KEY, entity TEXT NOT NULL, entity_id TEXT NOT NULL, action TEXT NOT NULL,
  details TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);

CREATE TABLE library_favorites (kind TEXT NOT NULL, item_id TEXT NOT NULL, PRIMARY KEY(kind, item_id));

CREATE INDEX idx_parties_name ON parties(name);
CREATE INDEX idx_parties_document ON parties(document);
CREATE INDEX idx_opportunities_stage ON opportunities(stage, status);
CREATE INDEX idx_products_sku ON products(sku);
CREATE INDEX idx_fin_due ON financial_entries(due_date, status);
CREATE INDEX idx_fin_party ON financial_entries(party_id);
CREATE INDEX idx_cash_account ON cash_movements(account_id, occurred_date);
CREATE INDEX idx_stock_product ON stock_movements(product_id);
CREATE INDEX idx_sales_party ON sales(party_id);
CREATE INDEX idx_audit_entity ON audit_log(entity, entity_id);

INSERT INTO meta(key, value) VALUES ('schema_version','1'), ('app','korvetlia-community');
INSERT INTO financial_accounts(id, name, kind, opening_balance_cents) VALUES ('acc-caixa','Caixa','cash',0);
