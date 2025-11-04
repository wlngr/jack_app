
import sqlite3

conn = sqlite3.connect("clients.db")
cursor = conn.cursor()

# Verificar se a coluna 'text' já existe na tabela 'notes'
cursor.execute("PRAGMA table_info(notes)")
columns = [col[1] for col in cursor.fetchall()]

if 'text' not in columns:
    print("🛠️ Adicionando coluna 'text' na tabela 'notes'...")
    cursor.execute("ALTER TABLE notes ADD COLUMN text TEXT")
    conn.commit()
    print("✅ Coluna adicionada com sucesso.")
else:
    print("✅ A coluna 'text' já existe.")

conn.close()
