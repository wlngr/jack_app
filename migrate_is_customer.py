
import sqlite3, os
DB = os.environ.get("JACK_DB") or "clients.db"
con = sqlite3.connect(DB)
cur = con.cursor()
cols = {r[1].lower() for r in cur.execute("PRAGMA table_info(clients)").fetchall()}
if "is_customer" not in cols:
    cur.execute("ALTER TABLE clients ADD COLUMN is_customer INTEGER DEFAULT 0")
    con.commit()
    print("Added column is_customer to", DB)
else:
    print("Column is_customer already exists in", DB)
con.close()
