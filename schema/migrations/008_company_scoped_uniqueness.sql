-- SPDX-License-Identifier: MIT
-- Korvetlia Community — migração 8: unicidade de SKU de produto, nome de conta
-- financeira e categoria (kind+nome) passa a ser POR EMPRESA (isolamento multiempresa).
-- Reconstrução preservando IDs e dados; FKs das demais tabelas continuam apontando
-- para os mesmos nomes de tabela.
PRAGMA foreign_keys = OFF;

CREATE TABLE products_v8 (
  id TEXT PRIMARY KEY,
  sku TEXT NOT NULL,
  name TEXT NOT NULL,
  kind TEXT NOT NULL DEFAULT 'product' CHECK(kind IN ('product','service')),
  category_id TEXT REFERENCES categories(id),
  unit TEXT NOT NULL DEFAULT 'un',
  price_cents INTEGER NOT NULL DEFAULT 0,
  cost_cents INTEGER NOT NULL DEFAULT 0,
  stock_milli INTEGER NOT NULL DEFAULT 0,
  min_stock_milli INTEGER NOT NULL DEFAULT 0,
  active INTEGER NOT NULL DEFAULT 1,
  description TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  max_stock_milli INTEGER NOT NULL DEFAULT 0,
  location TEXT NOT NULL DEFAULT '',
  barcode TEXT NOT NULL DEFAULT '',
  company_id TEXT NOT NULL DEFAULT 'default',
  UNIQUE(company_id, sku)
);
INSERT INTO products_v8(id, sku, name, kind, category_id, unit, price_cents, cost_cents, stock_milli,
  min_stock_milli, active, description, created_at, updated_at, max_stock_milli, location, barcode, company_id)
  SELECT id, sku, name, kind, category_id, unit, price_cents, cost_cents, stock_milli,
    min_stock_milli, active, description, created_at, updated_at, max_stock_milli, location, barcode, company_id
  FROM products;
DROP TABLE products;
ALTER TABLE products_v8 RENAME TO products;
CREATE INDEX idx_products_sku ON products(sku);
CREATE INDEX idx_products_company ON products(company_id);

CREATE TABLE categories_v8 (
  id TEXT PRIMARY KEY,
  kind TEXT NOT NULL CHECK(kind IN ('party','product','financial')),
  name TEXT NOT NULL,
  active INTEGER NOT NULL DEFAULT 1,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  company_id TEXT NOT NULL DEFAULT 'default',
  UNIQUE(company_id, kind, name)
);
INSERT INTO categories_v8(id, kind, name, active, created_at, company_id)
  SELECT id, kind, name, active, created_at, company_id FROM categories;
DROP TABLE categories;
ALTER TABLE categories_v8 RENAME TO categories;
CREATE INDEX idx_categories_company ON categories(company_id);

CREATE TABLE financial_accounts_v8 (
  id TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  kind TEXT NOT NULL DEFAULT 'bank',
  opening_balance_cents INTEGER NOT NULL DEFAULT 0,
  active INTEGER NOT NULL DEFAULT 1,
  company_id TEXT NOT NULL DEFAULT 'default',
  UNIQUE(company_id, name)
);
INSERT INTO financial_accounts_v8(id, name, kind, opening_balance_cents, active, company_id)
  SELECT id, name, kind, opening_balance_cents, active, company_id FROM financial_accounts;
DROP TABLE financial_accounts;
ALTER TABLE financial_accounts_v8 RENAME TO financial_accounts;
CREATE INDEX idx_fin_accounts_company ON financial_accounts(company_id);

PRAGMA foreign_keys = ON;

INSERT INTO meta(key, value) VALUES ('schema_version','8')
  ON CONFLICT(key) DO UPDATE SET value='8';
