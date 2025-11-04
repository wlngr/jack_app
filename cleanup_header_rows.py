# cleanup_header_rows.py — remove possíveis linhas de cabeçalho inseridas como dado
import sqlite3

DB = "clients.db"
con = sqlite3.connect(DB)
cur = con.cursor()

cols = [
  "Customer Name","Name of Contact","City","State","Phone","Email",
  "Yearly Volume","Last Call","Next Call"
]
conds = " OR ".join([f'"{c}" = ?' for c in cols])
params = cols[:]

cur.execute(f"DELETE FROM clients WHERE {conds}", params)
print("Removidos:", cur.rowcount)

con.commit()
con.close()
print("OK.")
