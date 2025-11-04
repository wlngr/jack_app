import sqlite3

def fix_filter_data(db_path="clients.db"):
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    updates = [
        ("UPDATE Clients SET source='Mailchimp' WHERE Email LIKE '%mailchimp%'", "Mailchimp"),
        ('UPDATE Clients SET status="Closed" WHERE obs LIKE "%closed%" OR "Customer Name" LIKE "%closed%"', "Closed"),
        ("UPDATE Clients SET is_active=1 WHERE is_active IS NULL", "Active"),
        ("UPDATE Clients SET is_duplicate=0 WHERE is_duplicate IS NULL", "Duplicates"),
        ("UPDATE Clients SET is_customer=1 WHERE is_customer IS NULL", "Customers")
    ]
    for sql, label in updates:
        cur.execute(sql)
        print(f"Updated {label}")
    conn.commit()
    conn.close()
    print("✔ Filter data correction complete.")

if __name__ == "__main__":
    fix_filter_data()
