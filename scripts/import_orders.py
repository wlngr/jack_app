# scripts/import_orders.py
# Usage:
#   python scripts/import_orders.py --db ./clients.db --csv ./orders_template.csv
import argparse, sqlite3, csv, sys
from datetime import datetime

def ensure_orders_table(conn: sqlite3.Connection):
    cur = conn.cursor()
    cur.execute(        """        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            client_id INTEGER NOT NULL,
            product_code TEXT NOT NULL,
            product_name TEXT,
            order_date TEXT NOT NULL,
            quantity REAL NOT NULL,
            FOREIGN KEY (client_id) REFERENCES clients(id)
        );
        """    )
    cur.execute("CREATE INDEX IF NOT EXISTS idx_orders_client ON orders(client_id)")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_orders_date ON orders(order_date)")
    conn.commit()

def valid_date(s: str):
    try:
        datetime.strptime(s, "%Y-%m-%d")
        return True
    except Exception:
        return False

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", required=True, help="Path to SQLite DB, e.g. ./clients.db")
    ap.add_argument("--csv", required=True, help="CSV with columns: client_id,product_code,product_name,order_date,quantity")
    args = ap.parse_args()

    conn = sqlite3.connect(args.db)
    ensure_orders_table(conn)
    cur = conn.cursor()

    inserted = 0
    with open(args.csv, newline='', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        required = ["client_id","product_code","order_date","quantity"]
        for r in reader:
            if not all(k in r and r[k] != "" for k in required):
                print(f"Skipping row (missing required fields): {r}", file=sys.stderr)
                continue
            try:
                float(r["quantity"])  # validate quantity
            except Exception:
                print(f"Skipping row (bad quantity): {r}", file=sys.stderr)
                continue
            # validate date
            d = r["order_date"]
            if not valid_date(d):
                print(f"Skipping row (bad date): {r}", file=sys.stderr)
                continue
            try:
                cur.execute(
                    """                    INSERT INTO orders (client_id, product_code, product_name, order_date, quantity)
                    VALUES (?, ?, ?, ?, ?)
                    """,                    (int(r["client_id"]), r["product_code"], r.get("product_name"), d, float(r["quantity"])))
                inserted += 1
            except Exception as e:
                print(f"Error inserting row {r}: {e}", file=sys.stderr)

    conn.commit()
    conn.close()
    print({"inserted": inserted})

if __name__ == "__main__":
    main()
