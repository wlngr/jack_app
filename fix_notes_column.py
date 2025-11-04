# fix_notes_column.py — opção rápida para alinhar a tabela notes
import sqlite3

DB = "clients.db"
con = sqlite3.connect(DB)
cur = con.cursor()

cols = [r[1] for r in cur.execute("PRAGMA table_info(notes)").fetchall()]
lower = {c.lower(): c for c in cols}

# cria a coluna "text" se não existir
if "text" not in lower:
    cur.execute('ALTER TABLE notes ADD COLUMN "text" TEXT')

# tenta preencher "text" a partir de alguma coluna existente
candidatos = ["note", "notes", "obs", "body", "content", "message", "description", "comentario", "descricao"]
src = None
for c in candidatos:
    if c in lower:
        src = lower[c]
        break

if src:
    cur.execute(f'UPDATE notes SET "text" = COALESCE("text", "{src}")')

con.commit()
con.close()
print("OK: coluna 'text' garantida/preenchida.")
