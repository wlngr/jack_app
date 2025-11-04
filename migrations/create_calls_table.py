# migrations/create_calls_table.py
import sqlite3, os

DB = os.path.abspath("./clients.db")
con = sqlite3.connect(DB)
cur = con.cursor()

cur.execute("""
CREATE TABLE IF NOT EXISTS calls (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    client_id INTEGER NOT NULL,
    scheduled_date TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending',
    outcome TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (client_id) REFERENCES clients(id)
);
""" )
cur.execute("CREATE INDEX IF NOT EXISTS idx_calls_scheduled ON calls(scheduled_date, status)")
cur.execute("CREATE INDEX IF NOT EXISTS idx_calls_client ON calls(client_id)")

con.commit()
con.close()
print("✅ Tabela 'calls' criada/atualizada em", DB)
