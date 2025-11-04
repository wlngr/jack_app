import os, sqlite3, re
from typing import List

DB_PATH = os.environ.get("DB_PATH", os.path.abspath(os.path.join(os.path.dirname(__file__), "clients.db")))

# Campos canônicos expostos para templates
EXPECTED = [
    "C. Code","months","Customer Name","Last Call","Next Call","obs","Salesman","Time Zone",
    "Name of Contact","Phone","Yearly Volume","Email","City","State","country",
    "Company Name","Company","Customer","Contact Name"
]

# Apelidos para resolver nomes de colunas reais
ALIASES = {
    "C. Code": ["C Code","C_Code","Ccode","CCode","Cust Code","Customer Code","Code","Cust_Code","cust_code"],
    "Customer Name": ["Company Name","Company","Customer","Name","CustomerName","Customer_Name","CustName","Client Name","Client"],
    "Company Name": ["Customer Name","Company","Customer","Name","CustomerName","Customer_Name","Client Name","Client"],
    "Company": ["Company Name","Customer Name","Customer","Name","CustomerName","Customer_Name","Client Name","Client"],
    "Customer": ["Customer Name","Company Name","Company","Name","CustomerName","Customer_Name","Client Name","Client"],
    "Contact Name": ["Name of Contact","Contact","ContactName","Contact_Name","Primary Contact","PrimaryContact"],
    "Last Call": ["LastCall","last_call","lastcall","Last_Call"],
    "Next Call": ["NextCall","next_call","nextcall","Next_Call"],
    "Time Zone": ["TimeZone","timezone","tz","Time_Zone"],
    "Yearly Volume": ["YearlyVolume","Annual Volume","AnnualVolume","Annual_Volume","Yearly_Volume"],
    "State": ["state","ST","st"],
    "City": ["city","Town","town"],
    "Email": ["email","E-mail","e_mail","E_mail"],
    "Phone": ["phone","Telephone","telephone","tel","Phone1","Phone_1","Phone_2","PhoneNumber","Phone_Number"],
    "country": ["Country","COUNTRY"]
}

def _norm(s: str) -> str:
    return re.sub(r'[^a-z0-9]', '', s.lower())

def dict_factory(cursor, row):
    d = {}
    for idx, col in enumerate(cursor.description):
        d[col[0]] = row[idx]
    return d

def connect():
    con = sqlite3.connect(DB_PATH, check_same_thread=False)
    con.row_factory = dict_factory
    return con

def table_columns(table: str) -> List[str]:
    con = connect(); cur = con.cursor()
    try:
        cur.execute(f"PRAGMA table_info({table})")
        rows = cur.fetchall()
    finally:
        con.close()
    cols = []
    for r in rows:
        if isinstance(r, dict):
            cols.append(r.get("name"))
        else:
            cols.append(r[1])
    return [c for c in cols if c]

def resolve_column(wanted: str, available: List[str]):
    low_map = {c.lower(): c for c in available}
    norm_map = {_norm(c): c for c in available}
    # direct (case-insensitive)
    if wanted.lower() in low_map:
        return low_map[wanted.lower()]
    # normalized direct
    wnorm = _norm(wanted)
    if wnorm in norm_map:
        return norm_map[wnorm]
    # try aliases
    for alt in ALIASES.get(wanted, []):
        if alt.lower() in low_map:
            return low_map[alt.lower()]
        anorm = _norm(alt)
        if anorm in norm_map:
            return norm_map[anorm]
    return None

# ---------- Ensure notes table exists ----------
def ensure_notes_table():
    con = connect(); cur = con.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS notes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            client_id INTEGER NOT NULL,
            content TEXT NOT NULL
        );
    """)
    con.commit()
    cols = [c.lower() for c in table_columns("notes")]
    if "created_at" not in cols:
        try: cur.execute("ALTER TABLE notes ADD COLUMN created_at TEXT NOT NULL DEFAULT (datetime('now'))")
        except Exception: pass
    if "updated_at" not in cols:
        try: cur.execute("ALTER TABLE notes ADD COLUMN updated_at TEXT NOT NULL DEFAULT (datetime('now'))")
        except Exception: pass
    con.commit(); con.close()

# ---------- Clients ----------
def list_clients(
    search: str = "",
    state: str = "",
    only_customers: int = 0,
    hide_mailchimp: int = 0,
    hide_closed: int = 0,
    hide_inactive: int = 0,
    hide_duplicate: int = 0,   # (reservado; não aplicado aqui)
    exclude_keywords: str = "",
    limit: int = 1000,
    offset: int = 0,
):
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    cur = con.cursor()

    # Resolve nomes de colunas reais no banco (pois podem variar)
    cur.execute('PRAGMA table_info(clients)')
    cols = [r[1] for r in cur.fetchall()]
    low = {c.lower(): c for c in cols}
    def col(*cands, default=None):
        for c in cands:
            cc = low.get(c.lower())
            if cc:
                return cc
        return default

    col_id      = col('id', 'ID')
    col_code    = col('C. Code', 'C Code', 'Customer Code', 'Code')
    col_cust    = col('Customer Name', 'Company Name', 'Company', 'Customer', 'Client', 'Name')
    col_contact = col('Name of Contact', 'Contact Name', 'Contact')
    col_city    = col('City')
    col_state   = col('State', 'ST')
    col_email   = col('Email', 'E-mail')
    col_phone   = col('Phone', 'Telephone', 'Tel')
    col_sales   = col('Salesman', 'Sales Rep', 'Salesperson', 'Rep')
    col_last    = col('Last Call', 'LastCall', 'last_call')
    col_next    = col('Next Call', 'NextCall', 'next_call')

    where = []
    params = []

    # Filtro por estado (case-insensitive)
    if state and col_state:
        where.append(f'LOWER("{col_state}") = LOWER(?)')
        params.append(state.strip())

    # only_customers => exige C. Code não vazio
    if only_customers and col_code:
        where.append(f'TRIM(COALESCE("{col_code}", "")) <> ""')

    # Excluir status por Next Call (termo em QUALQUER posição)
    if hide_mailchimp and col_next:
        where.append(f'UPPER(COALESCE("{col_next}", "")) NOT LIKE "%MAILCHIMP%"')
    if hide_closed and col_next:
        where.append(f'UPPER(COALESCE("{col_next}", "")) NOT LIKE "%CLOSED%"')
    if hide_inactive and col_next:
        where.append(f'UPPER(COALESCE("{col_next}", "")) NOT LIKE "%INACTIVE%"')

    # Busca textual ampla
    if search:
        like = f'%{search.strip()}%'
        text_cols = [c for c in [col_code, col_cust, col_email, col_phone, col_city, col_state, col_sales, col_contact] if c]
        if text_cols:
            blocks = [f'("{c}" LIKE ?)' for c in text_cols]
            where.append('(' + ' OR '.join(blocks) + ')')
            params.extend([like] * len(text_cols))

    # Palavras/chaves a excluir (separadas por vírgula)
    if exclude_keywords:
        tokens = [t.strip() for t in exclude_keywords.split(',') if t.strip()]
        text_cols = [c for c in [col_code, col_cust, col_email, col_phone, col_city, col_state, col_sales, col_contact] if c]
        for t in tokens:
            like = f'%{t}%'
            if text_cols:
                blocks = [f'("{c}" NOT LIKE ?)' for c in text_cols]
                where.append('(' + ' AND '.join(blocks) + ')')
                params.extend([like] * len(text_cols))

    where_sql = (" WHERE " + " AND ".join(where)) if where else ""

    # Total antes da paginação
    cur.execute(f'SELECT COUNT(*) AS cnt FROM clients{where_sql}', params)
    total = cur.fetchone()["cnt"]

    # Dados paginados
    order_sql = f' ORDER BY "{col_id}" DESC' if col_id else ''
    cur.execute(f'SELECT * FROM clients{where_sql}{order_sql} LIMIT ? OFFSET ?', params + [int(limit), int(offset)])
    rows = [dict(r) for r in cur.fetchall()]

    con.close()
    return {"count": total, "items": rows}

def get_client(client_id: int):
    cols = table_columns("clients")
    projection = ['rowid AS id']
    for name in EXPECTED:
        real = resolve_column(name, cols)
        if real:
            projection.append(f'"{real}" AS "{name}"')
    select_sql = ", ".join(projection)

    con = connect(); cur = con.cursor()
    cur.execute(f'SELECT {select_sql} FROM clients WHERE rowid = ?', (client_id,))
    row = cur.fetchone()
    con.close()
    return row

# ---------- Notes ----------
def list_notes(client_id: int):
    cols = [c.lower() for c in table_columns("notes")]
    has_created = "created_at" in cols
    has_updated = "updated_at" in cols

    select_cols = ['id','client_id','content']
    if has_created: select_cols.append('created_at')
    if has_updated: select_cols.append('updated_at')
    select_sql = ", ".join(select_cols)
    order_sql = "ORDER BY datetime(created_at) DESC, id DESC" if has_created else "ORDER BY id DESC"

    con = connect(); cur = con.cursor()
    cur.execute(f"SELECT {select_sql} FROM notes WHERE client_id=? {order_sql}", (client_id,))
    rows = cur.fetchall()
    for r in rows:
        if 'created_at' not in r: r['created_at'] = None
        if 'updated_at' not in r: r['updated_at'] = None
    con.close()
    return rows

def add_note(client_id: int, content: str) -> int:
    cols = [c.lower() for c in table_columns("notes")]
    has_created = "created_at" in cols
    has_updated = "updated_at" in cols

    con = connect(); cur = con.cursor()
    if has_created and has_updated:
        cur.execute("INSERT INTO notes (client_id, content, created_at, updated_at) VALUES (?, ?, datetime('now'), datetime('now'))",
                    (client_id, content))
    else:
        cur.execute("INSERT INTO notes (client_id, content) VALUES (?, ?)",
                    (client_id, content))
    con.commit()
    nid = cur.lastrowid
    con.close()
    return nid

def update_note(note_id: int, content: str):
    cols = [c.lower() for c in table_columns("notes")]
    has_updated = "updated_at" in cols

    con = connect(); cur = con.cursor()
    if has_updated:
        cur.execute("UPDATE notes SET content=?, updated_at=datetime('now') WHERE id=?", (content, note_id))
    else:
        cur.execute("UPDATE notes SET content=? WHERE id=?", (content, note_id))
    con.commit(); con.close()
