
import sqlite3, sys, os, re

# Mapa de nomes legados -> nomes destino (snake_case)
NAME_MAP = {
    "C. Code": "c_code",
    "C Code": "c_code",
    "C_Code": "c_code",
    "months": "months",
    "Customer Name": "customer_name",
    "CustomerName": "customer_name",
    "Last Call": "last_call",
    "Next Call": "next_call",
    "obs": "obs",
    "Salesman": "salesman",
    "Time Zone": "time_zone",
    "Name of Contact": "name_of_contact",
    "Phone": "phone",
    "Yearly Volume": "yearly_volume",
    "Email": "email",
    "City": "city",
    "State": "state",
    "country": "country",
    "Country": "country",
    "Status": "status",
    "loyal": "loyal",
}

DEST_COLS = [
    ("id", "INTEGER PRIMARY KEY AUTOINCREMENT"),
    ("c_code", "TEXT"),
    ("months", "INTEGER"),
    ("customer_name", "TEXT"),
    ("last_call", "TEXT"),
    ("next_call", "TEXT"),
    ("obs", "TEXT"),
    ("salesman", "TEXT"),
    ("time_zone", "TEXT"),
    ("name_of_contact", "TEXT"),
    ("phone", "TEXT"),
    ("yearly_volume", "TEXT"),
    ("email", "TEXT"),
    ("city", "TEXT"),
    ("state", "TEXT"),
    ("country", "TEXT"),
    ("status", "TEXT"),
    ("loyal", "INTEGER DEFAULT 0")
]

def norm(s):
    return re.sub(r"[^a-z0-9]+","", s.lower())

def guess_map(cols):
    # tenta casar por normalização
    guessed = {}
    for c in cols:
        n = norm(c)
        for legacy, dest in NAME_MAP.items():
            if norm(legacy) == n:
                guessed[c] = dest
                break
    return guessed

def main():
    if len(sys.argv) < 3:
        print("Uso: python convert_legacy_db.py <legacy.db> <saida_clients.db>")
        sys.exit(1)
    src = sys.argv[1]
    dst = sys.argv[2]
    if not os.path.exists(src):
        print("Arquivo não encontrado:", src); sys.exit(1)

    src_con = sqlite3.connect(src)
    src_cur = src_con.cursor()

    # Descobre a tabela de clientes (assume 'clients' ou algo parecido)
    # 1) se existir 'clients', usa
    # 2) senão, assume primeira tabela com coluna similar a 'Customer Name'
    tables = [r[0] for r in src_cur.execute("SELECT name FROM sqlite_master WHERE type='table';").fetchall()]
    table = None
    if "clients" in tables:
        table = "clients"
    else:
        for t in tables:
            cols = [r[1] for r in src_cur.execute(f"PRAGMA table_info({t});").fetchall()]
            if any(norm(c) in (norm("Customer Name"), norm("customer_name")) for c in cols):
                table = t; break
    if not table:
        print("Não encontrei tabela de clientes no banco legado."); sys.exit(1)

    legacy_cols = [r[1] for r in src_cur.execute(f"PRAGMA table_info({table});").fetchall()]
    mapping = guess_map(legacy_cols)

    # cria destino
    if os.path.exists(dst):
        os.remove(dst)
    dst_con = sqlite3.connect(dst)
    dst_cur = dst_con.cursor()

    # cria tabela clients destino
    cols_sql = ",\n            ".join([f"{n} {t}" for n,t in DEST_COLS])
    dst_cur.execute(f"""
        CREATE TABLE clients (
            {cols_sql}
        );
    """)
    # cria tabela notes
    dst_cur.execute("""
        CREATE TABLE IF NOT EXISTS notes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            client_id INTEGER,
            content TEXT NOT NULL,
            created_at TEXT,
            updated_at TEXT
        );
    """)
    dst_con.commit()

    # monta SELECT de origem → INSERT destino
    dest_names = [n for n,_ in DEST_COLS if n != "id"]
    src_exprs = []
    for d in dest_names:
        # encontra qual coluna legacy alimenta 'd'
        src_col = None
        for legacy_name, dest_name in mapping.items():
            if dest_name == d:
                src_col = legacy_name
                break
        if src_col is None:
            # se não existe no legado, usa default
            if d == "loyal":
                src_exprs.append("0")
            else:
                src_exprs.append("NULL")
        else:
            src_exprs.append(f'"{src_col}"')  # quotado p/ nomes com espaço/ponto

    select_sql = ", ".join(src_exprs)
    insert_sql = ", ".join(dest_names)

    dst_cur.execute(f"""
        INSERT INTO clients ({insert_sql})
        SELECT {select_sql} FROM "{table}";
    """)
    dst_con.commit()

    # pequenos índices úteis
    dst_cur.execute("CREATE INDEX IF NOT EXISTS idx_clients_customer_name ON clients(customer_name);")
    dst_cur.execute("CREATE INDEX IF NOT EXISTS idx_clients_state ON clients(state);")
    dst_con.commit()

    src_con.close()
    dst_con.close()
    print("Conversão concluída. Saída:", dst)

if __name__ == "__main__":
    main()
