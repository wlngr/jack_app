-- Add 'is_customer' flag to clients (0/1), default 0
ALTER TABLE clients ADD COLUMN is_customer INTEGER DEFAULT 0;