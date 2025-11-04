import sqlite3
import sys
import os
from contextlib import closing

REQUIRED_COLUMNS = {
    "source": "TEXT",
    "status": "TEXT",
    "is_active": "INTEGER DEFAULT 1",
    "is_duplicate": "INTEGER DEFAULT 0",
    "is_customer": "INTEGER DEFAULT 0",
}

def get_conn(db_path: str):
    if not os.path.exists(db_path):
        raise SystemExit(f"Database file not found: {db_path}")
    return sqlite3.connect(db_path)

def table_columns(conn, table_name: str):
    with closing(conn.cursor()) as cur:
        cur.execute(f'PRAGMA table_info("{table_name}")')
        return {row[1] for row in cur.fetchall()}  # set of column names

def add_missing_columns(conn, table_name: str):
    existing = table_columns(conn, table_name)
    missing = [c for c in REQUIRED_COLUMNS.keys() if c not in existing]
    if not missing:
        print("✔ No changes needed. All required columns already exist.")
        return 0
    with closing(conn.cursor()) as cur:
        for col in missing:
            ddl = REQUIRED_COLUMNS[col]
            sql = f'ALTER TABLE "{table_name}" ADD COLUMN {col} {ddl}'
            print(f"→ Adding column: {col} {ddl}")
            cur.execute(sql)
    conn.commit()
    print(f"✔ Added {len(missing)} column(s): {', '.join(missing)}")
    return len(missing)

def main():
    # usage: python fix_db_columns.py [path_to_db] [table_name]
    db_path = sys.argv[1] if len(sys.argv) > 1 else "clients.db"
    table_name = sys.argv[2] if len(sys.argv) > 2 else "Clients"
    with get_conn(db_path) as conn:
        print(f"Checking table '{table_name}' in {db_path} ...")
        try:
            changed = add_missing_columns(conn, table_name)
            print("Done.")
        except sqlite3.OperationalError as e:
            print("✘ SQLite error:", e)
            sys.exit(1)

if __name__ == "__main__":
    main()
