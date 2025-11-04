import sqlite3

conn = sqlite3.connect("clients.db")
conn.row_factory = sqlite3.Row
rows = conn.execute("SELECT * FROM clients").fetchall()

print("🔍 Verificando todos os campos da tabela 'clients'...\n")
for row in rows:
    for field in row.keys():
        value = str(row[field]).lower().replace(" ", "")
        if "closed" in value or "mailchimp" in value:
            print(f"🚨 Encontrado em ID {row['id']} | Campo: {field} | Valor: {row[field]}")
            break  # Mostra uma vez por cliente

conn.close()
