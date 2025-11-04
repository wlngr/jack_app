-- migrations/003_call_planner.sql
PRAGMA foreign_keys=ON;

CREATE TABLE IF NOT EXISTS call_plans (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    client_id INTEGER NOT NULL,
    title TEXT NOT NULL,
    notes TEXT,
    priority TEXT CHECK(priority IN ('low','normal','high')) DEFAULT 'normal',
    status TEXT CHECK(status IN ('scheduled','done','skipped','canceled')) DEFAULT 'scheduled',
    due_at TEXT NOT NULL,
    duration_minutes INTEGER DEFAULT 15,
    recurrence TEXT CHECK(recurrence IN ('none','daily','weekly','monthly','quarterly','yearly')) DEFAULT 'none',
    tz TEXT DEFAULT 'America/New_York',
    created_at TEXT DEFAULT (datetime('now')),
    updated_at TEXT DEFAULT (datetime('now')),
    FOREIGN KEY (client_id) REFERENCES clients(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS call_outcomes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    call_plan_id INTEGER NOT NULL,
    outcome TEXT CHECK(outcome IN ('completed','no_answer','rescheduled','voicemail','skipped','canceled')) NOT NULL,
    outcome_notes TEXT,
    occurred_at TEXT DEFAULT (datetime('now')),
    FOREIGN KEY (call_plan_id) REFERENCES call_plans(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_call_plans_due_at ON call_plans(due_at);
CREATE INDEX IF NOT EXISTS idx_call_plans_client ON call_plans(client_id);

CREATE TRIGGER IF NOT EXISTS trg_call_plans_updated_at
AFTER UPDATE ON call_plans
FOR EACH ROW
BEGIN
    UPDATE call_plans SET updated_at = datetime('now') WHERE id = NEW.id;
END;