import sqlite3

def fix_client_columns(db_path="clients.db"):
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    columns = [
        ('"Customer Name"', "TEXT"),
        ('"Name of Contact"', "TEXT"),
        ('"Last Call"', "TEXT"),
        ('"Next Call"', "TEXT"),
        ('"Yearly Volume"', "TEXT"),
        ('"Time Zone"', "TEXT"),
        ('obs', "TEXT"),
        ('Salesman', "TEXT"),
        ('Phone', "TEXT"),
        ('Email', "TEXT"),
        ('City', "TEXT"),
        ('State', "TEXT"),
        ('country', "TEXT")
    ]
    added = []
    for name, type_ in columns:
        try:
            cur.execute(f'ALTER TABLE "Clients" ADD COLUMN {name} {type_}')
            added.append(name)
            print(f"Added column: {name}")
        except sqlite3.OperationalError:
            print(f"Column {name} already exists.")
    conn.commit()
    conn.close()
    print("✔ Database update complete.")
    if added:
        print("Added:", ", ".join(added))
    else:
        print("No new columns were needed.")

if __name__ == "__main__":
    fix_client_columns()
