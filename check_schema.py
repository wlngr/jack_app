
import sqlite3, os, json
DB = os.environ.get("JACK_DB") or "clients.db"
con = sqlite3.connect(DB)
cur = con.cursor()
cols = cur.execute("PRAGMA table_info(clients)").fetchall()
print(json.dumps([{"cid":r[0], "name":r[1], "type":r[2]} for r in cols], indent=2))
con.close()
