
# Usage: python mark_customers_from_csv.py names.csv [clients.db]
import sys, sqlite3, os
if len(sys.argv) < 2:
    print("Usage: python mark_customers_from_csv.py names.csv [clients.db]")
    raise SystemExit(2)
csv_path = sys.argv[1]
DB = sys.argv[2] if len(sys.argv) >= 3 else (os.environ.get("JACK_DB") or "clients.db")
conn = sqlite3.connect(DB)
cur = conn.cursor()
cols = [r[1].lower() for r in cur.execute("PRAGMA table_info(clients)").fetchall()]
# detect name column
name_col = None
for k in ["customer name","customer_name","name","company","company name"]:
    if k in cols:
        name_col = k
        break
if not name_col:
    print("Could not detect the customer name column in 'clients' table.")
    raise SystemExit(3)
if "is_customer" not in cols:
    cur.execute("ALTER TABLE clients ADD COLUMN is_customer INTEGER DEFAULT 0")
    conn.commit()
names = [line.strip() for line in open(csv_path, "r", encoding="utf-8") if line.strip()]
updated = 0
for nm in names:
    cur.execute(f"UPDATE clients SET is_customer=1 WHERE lower({name_col})=lower(?)", (nm,))
    updated += cur.rowcount
conn.commit()
conn.close()
print(f"Updated {updated} rows in {DB}.")
