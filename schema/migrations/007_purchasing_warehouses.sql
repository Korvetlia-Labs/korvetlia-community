-- SPDX-License-Identifier: MIT
-- Korvetlia Community — migração 7: múltiplos depósitos/locais, transferências internas,
-- requisições/cotações/aprovação de compras e recebimento parcial (notas de recebimento).
-- Migração aditiva: produtos existentes têm o saldo alocado no depósito principal.
PRAGMA foreign_keys = ON;

CREATE TABLE warehouses (
  id TEXT PRIMARY KEY,
  company_id TEXT NOT NULL DEFAULT 'default',
  name TEXT NOT NULL,
  code TEXT NOT NULL DEFAULT '',
  address TEXT NOT NULL DEFAULT '',
  active INTEGER NOT NULL DEFAULT 1,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE(company_id, name)
);
CREATE UNIQUE INDEX idx_warehouses_company_code ON warehouses(company_id, code) WHERE code != '';
CREATE INDEX idx_warehouses_company ON warehouses(company_id);
INSERT INTO warehouses(id, company_id, name, code) VALUES ('wh-default', 'default', 'Depósito Principal', 'PRINCIPAL');

CREATE TABLE warehouse_stock (
  warehouse_id TEXT NOT NULL REFERENCES warehouses(id) ON DELETE CASCADE,
  product_id TEXT NOT NULL REFERENCES products(id) ON DELETE CASCADE,
  company_id TEXT NOT NULL DEFAULT 'default',
  qty_milli INTEGER NOT NULL DEFAULT 0 CHECK(qty_milli >= 0),
  PRIMARY KEY (warehouse_id, product_id)
);
CREATE INDEX idx_warehouse_stock_product ON warehouse_stock(product_id);
CREATE INDEX idx_warehouse_stock_company ON warehouse_stock(company_id);
INSERT INTO warehouse_stock(warehouse_id, product_id, company_id, qty_milli)
  SELECT 'wh-default', id, 'default', stock_milli FROM products
  WHERE company_id='default' AND kind='product' AND stock_milli > 0;

CREATE TABLE stock_transfers (
  id TEXT PRIMARY KEY,
  company_id TEXT NOT NULL DEFAULT 'default',
  product_id TEXT NOT NULL REFERENCES products(id),
  from_warehouse_id TEXT NOT NULL REFERENCES warehouses(id),
  to_warehouse_id TEXT NOT NULL REFERENCES warehouses(id),
  qty_milli INTEGER NOT NULL CHECK(qty_milli > 0),
  notes TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX idx_stock_transfers_company ON stock_transfers(company_id, created_at);
CREATE INDEX idx_stock_transfers_product ON stock_transfers(product_id);

CREATE TABLE purchase_requests (
  id TEXT PRIMARY KEY,
  company_id TEXT NOT NULL DEFAULT 'default',
  number TEXT NOT NULL UNIQUE,
  requester TEXT NOT NULL DEFAULT '',
  notes TEXT NOT NULL DEFAULT '',
  status TEXT NOT NULL DEFAULT 'draft'
    CHECK(status IN ('draft','submitted','approved','rejected','cancelled')),
  competence_date TEXT NOT NULL DEFAULT CURRENT_DATE,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX idx_purchase_requests_company ON purchase_requests(company_id, status);

CREATE TABLE purchase_request_items (
  id TEXT PRIMARY KEY,
  request_id TEXT NOT NULL REFERENCES purchase_requests(id) ON DELETE CASCADE,
  product_id TEXT REFERENCES products(id),
  description TEXT NOT NULL DEFAULT '',
  qty_milli INTEGER NOT NULL CHECK(qty_milli > 0),
  estimated_unit_cost_cents INTEGER NOT NULL DEFAULT 0 CHECK(estimated_unit_cost_cents >= 0),
  line_total_cents INTEGER NOT NULL DEFAULT 0 CHECK(line_total_cents >= 0)
);
CREATE INDEX idx_purchase_request_items_request ON purchase_request_items(request_id);

CREATE TABLE purchase_quotes (
  id TEXT PRIMARY KEY,
  company_id TEXT NOT NULL DEFAULT 'default',
  number TEXT NOT NULL UNIQUE,
  request_id TEXT REFERENCES purchase_requests(id) ON DELETE SET NULL,
  supplier_party_id TEXT NOT NULL REFERENCES parties(id),
  status TEXT NOT NULL DEFAULT 'submitted'
    CHECK(status IN ('draft','submitted','selected','rejected','cancelled')),
  total_cents INTEGER NOT NULL DEFAULT 0 CHECK(total_cents >= 0),
  valid_until TEXT NOT NULL DEFAULT '',
  delivery_days INTEGER NOT NULL DEFAULT 0 CHECK(delivery_days >= 0),
  notes TEXT NOT NULL DEFAULT '',
  purchase_id TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX idx_purchase_quotes_request ON purchase_quotes(request_id, status);
CREATE INDEX idx_purchase_quotes_company ON purchase_quotes(company_id, status);

CREATE TABLE purchase_quote_items (
  id TEXT PRIMARY KEY,
  quote_id TEXT NOT NULL REFERENCES purchase_quotes(id) ON DELETE CASCADE,
  product_id TEXT REFERENCES products(id),
  description TEXT NOT NULL DEFAULT '',
  qty_milli INTEGER NOT NULL CHECK(qty_milli > 0),
  unit_cost_cents INTEGER NOT NULL DEFAULT 0 CHECK(unit_cost_cents >= 0),
  line_total_cents INTEGER NOT NULL DEFAULT 0 CHECK(line_total_cents >= 0)
);
CREATE INDEX idx_purchase_quote_items_quote ON purchase_quote_items(quote_id);

CREATE TABLE goods_receipts (
  id TEXT PRIMARY KEY,
  company_id TEXT NOT NULL DEFAULT 'default',
  purchase_id TEXT NOT NULL REFERENCES purchases(id) ON DELETE CASCADE,
  number TEXT NOT NULL UNIQUE,
  received_date TEXT NOT NULL DEFAULT CURRENT_DATE,
  notes TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX idx_goods_receipts_purchase ON goods_receipts(purchase_id, created_at);

CREATE TABLE goods_receipt_items (
  id TEXT PRIMARY KEY,
  receipt_id TEXT NOT NULL REFERENCES goods_receipts(id) ON DELETE CASCADE,
  purchase_item_id TEXT NOT NULL REFERENCES purchase_items(id),
  product_id TEXT REFERENCES products(id),
  qty_milli INTEGER NOT NULL CHECK(qty_milli > 0),
  unit_cost_cents INTEGER NOT NULL DEFAULT 0 CHECK(unit_cost_cents >= 0),
  line_total_cents INTEGER NOT NULL DEFAULT 0 CHECK(line_total_cents >= 0)
);
CREATE INDEX idx_goods_receipt_items_item ON goods_receipt_items(purchase_item_id);

INSERT INTO meta(key, value) VALUES ('schema_version','7')
  ON CONFLICT(key) DO UPDATE SET value='7';
