-- 01_create_ai_tables.sql
-- Non-destructive migration for AI add-on (Option A)
-- Creates separate tables that reference clients(id). Existing app remains intact.

BEGIN;

CREATE TABLE IF NOT EXISTS ai_results (
  id INTEGER PRIMARY KEY,
  client_id INTEGER NOT NULL,
  model_version TEXT,
  ai_score REAL,               -- 0..1 priority/risk score (nullable)
  ai_flags TEXT,               -- JSON text: e.g., ["mailchimp","closed","duplicate"]
  created_at TEXT DEFAULT (datetime('now')),
  FOREIGN KEY(client_id) REFERENCES clients(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_ai_results_client_created
ON ai_results(client_id, created_at);

CREATE TABLE IF NOT EXISTS note_summaries (
  id INTEGER PRIMARY KEY,
  client_id INTEGER NOT NULL,
  note_count INTEGER DEFAULT 0,
  ai_summary TEXT,             -- latest summary for this client's notes (nullable)
  suggested_next_action TEXT,  -- suggested next action (nullable)
  created_at TEXT DEFAULT (datetime('now')),
  FOREIGN KEY(client_id) REFERENCES clients(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_note_summaries_client_created
ON note_summaries(client_id, created_at);

COMMIT;
