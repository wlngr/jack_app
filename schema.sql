-- Virtual Inventory schema (SQLite)
PRAGMA foreign_keys=ON;

CREATE TABLE IF NOT EXISTS products (
  id INTEGER PRIMARY KEY,
  code TEXT UNIQUE NOT NULL,
  name TEXT,
  description TEXT NOT NULL,
  unit TEXT DEFAULT 'pcs'
);

CREATE TABLE IF NOT EXISTS purchases (
  id INTEGER PRIMARY KEY,
  client_id INTEGER NOT NULL,
  product_id INTEGER NOT NULL,
  qty REAL NOT NULL,
  purchased_at TEXT NOT NULL,     -- ISO: YYYY-MM-DD or YYYY-MM-DD HH:MM
  price_total REAL,
  doc_ref TEXT,
  FOREIGN KEY(product_id) REFERENCES products(id)
);
CREATE INDEX IF NOT EXISTS idx_purchases_client_product_date
  ON purchases(client_id, product_id, purchased_at);

CREATE TABLE IF NOT EXISTS client_product_settings (
  client_id INTEGER NOT NULL,
  product_id INTEGER NOT NULL,
  lead_time_days INTEGER DEFAULT 7,
  safety_stock REAL DEFAULT 0,
  default_pack REAL,
  PRIMARY KEY (client_id, product_id),
  FOREIGN KEY(product_id) REFERENCES products(id)
);