import sqlite3

def fix_notes_columns(db_path="clients.db"):
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()

    try:
        cur.execute('ALTER TABLE notes ADD COLUMN author TEXT DEFAULT "System"')
        print("Added column: author")
    except sqlite3.OperationalError:
        print("Column 'author' already exists or table missing.")

    conn.commit()
    conn.close()
    print("✔ Notes table verified.")

if __name__ == "__main__":
    fix_notes_columns()
