# new_client_routes.py
# Add-on: evita duplicidade por "C. Code" e cria nome automático quando faltar.
from fastapi import Request, Form, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse
import sqlite3, os

def _connect():
    DB_PATH = os.environ.get("DB_PATH", os.path.abspath(os.path.join(os.path.dirname(__file__), "clients.db")))
    con = sqlite3.connect(DB_PATH, check_same_thread=False)
    return con

def _table_columns(table):
    con = _connect()
    cur = con.cursor()
    try:
        cur.execute(f"PRAGMA table_info({table})")
        cols = [r[1] for r in cur.fetchall()]
    finally:
        con.close()
    return cols

_ALIASES = {
    "C. Code": ["C Code","Customer Code","Code","C_Code","Ccode","CCode"],
    "Customer Name": ["Company Name","Company","Customer","Client","Client Name","Name","CustomerName"],
    "Name of Contact": ["Contact Name","Primary Contact","Contact","Contact_Name"],
    "Phone": ["Telephone","Tel","phone"],
    "Email": ["E-mail","email","e_mail"],
    "City": ["city","Town"],
    "State": ["state","ST"],
    "country": ["Country"],
    "Salesman": ["Sales Rep","Salesperson","Rep"],
    "Last Call": ["LastCall","last_call","Last_Call"],
    "Next Call": ["NextCall","next_call","Next_Call"],
    "obs": ["Notes","Observations","Remark","Observation"],
    "Yearly Volume": ["Annual Volume","AnnualVolume","YearlyVolume"],
    "Time Zone": ["timezone","TimeZone","tz"],
}

def _resolve_db_col(canonical_key, available_cols):
    low = {c.lower(): c for c in available_cols}
    if canonical_key.lower() in low:
        return low[canonical_key.lower()]
    for alt in _ALIASES.get(canonical_key, []):
        if alt.lower() in low:
            return low[alt.lower()]
    return None

def _find_by_code(code: str):
    if not code:
        return None
    con = _connect()
    cur = con.cursor()
    try:
        cur.execute('SELECT id FROM clients WHERE "C. Code" = ? COLLATE NOCASE LIMIT 1', (code.strip(),))
        row = cur.fetchone()
        return row[0] if row else None
    finally:
        con.close()

def _insert_client(payload):
    cols = _table_columns("clients")
    if not cols:
        raise RuntimeError("Tabela 'clients' não encontrada.")
    to_cols, to_vals = [], []
    preferred = ["C. Code","Customer Name","Company Name","Company","Customer",
                 "Name of Contact","Phone","Email","City","State","country",
                 "Salesman","Next Call","Last Call","obs","Yearly Volume","Time Zone"]
    for key in preferred:
        if key in payload and payload[key] not in (None, ""):
            resolved = _resolve_db_col(key, cols)
            if resolved:
                to_cols.append(f'"{resolved}"')
                to_vals.append(payload[key])
    if not to_cols:
        raise ValueError("Nenhum campo válido para inserir no 'clients'.")
    placeholders = ", ".join(["?"] * len(to_cols))
    col_sql = ", ".join(to_cols)
    sql = f"INSERT INTO clients ({col_sql}) VALUES ({placeholders})"
    con = _connect()
    cur = con.cursor()
    cur.execute(sql, to_vals)
    con.commit()
    rid = cur.lastrowid
    con.close()
    return rid

def register_new_client_routes(app, templates):
    @app.get("/clients/new", response_class=HTMLResponse)
    async def new_client_form(request: Request):
        return templates.TemplateResponse("client_new.html", {"request": request})

    @app.post("/clients/new")
    async def new_client_submit(
        request: Request,
        ccode: str = Form(""),
        company: str = Form(""),
        contact: str = Form(""),
        phone: str = Form(""),
        email: str = Form(""),
        city: str = Form(""),
        state: str = Form(""),
        country: str = Form(""),
        salesman: str = Form(""),
        next_call: str = Form(""),
        last_call: str = Form(""),
        notes: str = Form("")
    ):
        # Se já existe por C. Code, redireciona para o existente
        existing = _find_by_code(ccode)
        if existing:
            return RedirectResponse(url=f"/client/{existing}", status_code=303)

        payload = {
            "C. Code": (ccode or "").strip(),
            "Customer Name": (company or "").strip(),
            "Company Name": (company or "").strip(),
            "Name of Contact": (contact or "").strip(),
            "Phone": (phone or "").strip(),
            "Email": (email or "").strip(),
            "City": (city or "").strip(),
            "State": (state or "").strip(),
            "country": (country or "").strip(),
            "Salesman": (salesman or "").strip(),
            "Next Call": (next_call or "").strip(),
            "Last Call": (last_call or "").strip(),
            "obs": (notes or "").strip(),
        }
        # remove vazios
        payload = {k: v for k, v in payload.items() if v}

        # Nome automático se faltar (usa a primeira coluna de nome disponível no DB)
        cols = _table_columns("clients")
        name_keys = [k for k in ["Customer Name","Company Name","Company","Customer"] if _resolve_db_col(k, cols)]
        has_name = any(payload.get(k) for k in name_keys)
        if (not has_name) and ccode and name_keys:
            payload[name_keys[0]] = f"Code {ccode.strip()}"

        try:
            new_id = _insert_client(payload)
        except Exception as e:
            return HTMLResponse(f"<h3>Erro ao salvar cliente:</h3><pre>{e}</pre>", status_code=400)
        return RedirectResponse(url=f"/client/{new_id}", status_code=303)
