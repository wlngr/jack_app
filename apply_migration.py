import sqlite3

db_path = "clients.db"
sql_path = "migrations/003_call_planner.sql"

with open(sql_path, "r", encoding="utf-8") as f:
    sql = f.read()

conn = sqlite3.connect(db_path)
conn.executescript(sql)
conn.commit()
conn.close()

print("Migração aplicada com sucesso!")
