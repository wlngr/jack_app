
import sqlite3

conn = sqlite3.connect("clients.db")
cursor = conn.cursor()

cursor.execute("PRAGMA table_info(clients)")
columns = cursor.fetchall()

print("📋 Colunas da tabela 'clients':")
for col in columns:
    print(f"- {col[1]}")

conn.close()
