# client_edit_routes.py
from fastapi import Request, Form, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse
import sqlite3, os

def _connect():
    DB_PATH = os.environ.get("DB_PATH", os.path.abspath(os.path.join(os.path.dirname(__file__), "clients.db")))
    con = sqlite3.connect(DB_PATH, check_same_thread=False)
    return con

def _table_columns(table):
    con = _connect();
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
    "Name of Contact": ["Contact Name","Primary Contact","Contact","Contact_Name","contact_name"],
    "Phone": ["Telephone","Tel","phone"],
    "Email": ["E-mail","email","e_mail"],
    "City": ["city","Town"],
    "State": ["state","ST"],
    "Salesman": ["Sales Rep","Salesperson","Rep"],
    "Last Call": ["LastCall","last_call","Last_Call"],
    "Next Call": ["NextCall","next_call","Next_Call"],
    "obs": ["Notes","Observations","Remark","Observation"],
}

def _resolve_db_col(canonical_key, available_cols):
    low = {c.lower(): c for c in available_cols}
    if canonical_key.lower() in low:
        return low[canonical_key.lower()]
    for alt in _ALIASES.get(canonical_key, []):
        if alt.lower() in low:
            return low[alt.lower()]
    return None

def _get_client(client_id: int):
    try:
        import db
        return db.get_client(client_id)
    except Exception:
        con = _connect()
        cur = con.cursor()
        try:
            cur.execute("SELECT * FROM clients WHERE id=?", (client_id,))
            colnames = [d[0] for d in cur.description]
            row = cur.fetchone()
            if not row:
                return None
            return dict(zip(colnames, row))
        finally:
            con.close()

def _update_client(client_id: int, payload: dict):
    cols = _table_columns("clients")
    if not cols:
        raise RuntimeError("Tabela 'clients' não encontrada.")

    sets, vals = [], []
    for key, val in payload.items():
        if val is None:
            continue
        resolved = _resolve_db_col(key, cols)
        if resolved:
            sets.append(f'"{resolved}" = ?')
            vals.append(val)

    if not sets:
        return

    sql = f'UPDATE clients SET {", ".join(sets)} WHERE id = ?'
    vals.append(client_id)

    con = _connect()
    cur = con.cursor()
    cur.execute(sql, vals)
    con.commit()
    con.close()

def register_edit_routes(app, templates):
    @app.get("/clients/{client_id}/edit", response_class=HTMLResponse)
    async def edit_form(request: Request, client_id: int):
        c = _get_client(client_id)
        if not c:
            raise HTTPException(status_code=404, detail="Client not found")
        return templates.TemplateResponse("client_edit.html", {"request": request, "client": c})

    @app.post("/clients/{client_id}/edit")
    async def edit_submit(
        request: Request, client_id: int,
        company: str = Form(""),
        contact: str = Form(""),
        phone: str = Form(""),
        email: str = Form(""),
        city: str = Form(""),
        state: str = Form(""),
        salesman: str = Form(""),
        last_call: str = Form(""),
        next_call: str = Form(""),
        notes: str = Form("")
    ):
        c = _get_client(client_id)
        if not c:
            raise HTTPException(status_code=404, detail="Client not found")

        payload = {
            "Customer Name": (company or "").strip(),
            "Company Name": (company or "").strip(),
            "Company": (company or "").strip(),
            "Customer": (company or "").strip(),
            "Name of Contact": (contact or "").strip(),
            "Phone": (phone or "").strip(),
            "Email": (email or "").strip(),
            "City": (city or "").strip(),
            "State": (state or "").strip(),
            "Salesman": (salesman or "").strip(),
            "Last Call": (last_call or "").strip(),
            "Next Call": (next_call or "").strip(),
            "obs": (notes or "").strip(),
        }
        payload = {k: v for k, v in payload.items() if v}

        try:
            _update_client(client_id, payload)
        except Exception as e:
            return HTMLResponse(f"<h3>Erro ao salvar:</h3><pre>{e}</pre>", status_code=400)

        return RedirectResponse(url=f"/client/{client_id}", status_code=303)
