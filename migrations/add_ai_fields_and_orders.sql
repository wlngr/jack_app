-- add_ai_fields_and_orders.sql
-- Run this on your SQLite database (clients.db) once.

-- 1) Add AI fields to clients
PRAGMA foreign_keys=off;
BEGIN TRANSACTION;

ALTER TABLE clients ADD COLUMN ai_time_to_buy_date TEXT;
ALTER TABLE clients ADD COLUMN ai_time_to_buy_score INTEGER;
ALTER TABLE clients ADD COLUMN ai_virtual_inventory REAL;
ALTER TABLE clients ADD COLUMN ai_reorder_point REAL;
ALTER TABLE clients ADD COLUMN ai_flags TEXT;

COMMIT;
PRAGMA foreign_keys=on;

-- 2) Orders table (client_id FK)
CREATE TABLE IF NOT EXISTS orders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    client_id INTEGER NOT NULL,
    product_code TEXT NOT NULL,
    product_name TEXT,
    order_date TEXT NOT NULL, -- YYYY-MM-DD
    quantity REAL NOT NULL,
    FOREIGN KEY (client_id) REFERENCES clients(id)
);
CREATE INDEX IF NOT EXISTS idx_orders_client ON orders(client_id);
CREATE INDEX IF NOT EXISTS idx_orders_date ON orders(order_date);
