import os
import sqlite3
from typing import Optional, Dict, Any, List
from collections import defaultdict
from datetime import datetime

from fastapi import FastAPI, Request, HTTPException, Query, Body, Form, status
from fastapi.responses import HTMLResponse, Response, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

# --- Safe migration block for 'created_at' column ---
conn = sqlite3.connect("clients.db")
cur = conn.cursor()
try:
    cur.execute("PRAGMA table_info(notes)")
    cols = [r[1] for r in cur.fetchall()]
    if "created_at" not in cols:
        cur.execute("ALTER TABLE notes ADD COLUMN created_at TEXT")
        conn.commit()
        print("[DB MIGRATION] Column 'created_at' added to notes table.")
    else:
        print("[DB MIGRATION] Column 'created_at' already exists.")
except Exception as e:
    print("[DB MIGRATION ERROR]", e)
finally:
    conn.close()
# -----------------------------------------------------

app = FastAPI(title="Jack App (Sales Manager + Call Planner — fixed)")

# Paths
APP_DIR = os.path.dirname(os.path.abspath(__file__))
TEMPLATES_DIR = os.path.join(APP_DIR, "templates")
STATIC_DIR = os.path.join(APP_DIR, "static")
DB_PATH = os.path.join(APP_DIR, "clients.db")

# Static & templates
if os.path.isdir(STATIC_DIR):
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
templates = Jinja2Templates(directory=TEMPLATES_DIR) if os.path.isdir(TEMPLATES_DIR) else None

def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

# -------------------- ROOTS --------------------
@app.get("/", response_class=HTMLResponse)
def home(request: Request):
    if templates and os.path.isfile(os.path.join(TEMPLATES_DIR, "index.html")):
        return templates.TemplateResponse("index.html", {"request": request})
    return HTMLResponse("<h3>Templates folder not found</h3>", status_code=200)

@app.get("/client/{client_id}", response_class=HTMLResponse)
def client_page(request: Request, client_id: int):
    if templates and os.path.isfile(os.path.join(TEMPLATES_DIR, "client.html")):
        return templates.TemplateResponse("client.html", {"request": request, "client_id": client_id})
    return HTMLResponse(f"<h3>Client {client_id}</h3>", status_code=200)

@app.get("/favicon.ico")
def favicon():
    return Response(status_code=204)

@app.get("/healthz")
def healthz():
    return {"ok": True}

@app.get("/api/dbinfo")
def dbinfo():
    exists = os.path.exists(DB_PATH)
    info = {"db_path": DB_PATH, "exists": exists}
    if not exists:
        return info
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT name FROM sqlite_master WHERE type='table'")
    info["tables"] = [r[0] for r in cur.fetchall()]
    try:
        cur.execute("SELECT COUNT(1) FROM notes")
        info["notes_count"] = cur.fetchone()[0]
    except Exception:
        info["notes_count"] = "n/a"
    conn.close()
    return info

# -------------------- CLIENTS NORMALIZATION --------------------
SYNONYMS = {
    "id": ["id", "rowid"],
    "ccode": ["c. code", "c code", "c_code", "code", "customer code", "customer_code", "c"],
    "customer_name": ["customer name", "customer_name", "name", "company", "company name"],
    "contact_name": ["name of contact", "contact name", "contact", "contato", "nome do contato"],
    "city": ["city", "cidade"],
    "state": ["state", "estado"],
    "country": ["country", "pais", "país"],
    "email": ["email", "e-mail"],
    "phone": ["phone", "telefone", "tel"],
    "salesman": ["salesman", "rep", "representative", "sales rep", "salesperson"],
    "timezone": ["time zone", "timezone", "tz"],
    "yearly_volume": ["yearly volume", "yearly_volume", "annual volume", "annual_volume", "volume"],
    "last_call": ["last call", "last_call", "lastcall", "lc"],
    "next_call": ["next call", "next_call", "nextcall", "nc"],
    "obs": ["obs", "notes", "observations", "observation"],
    "is_customer": ["is_customer", "existing_customer", "current_customer", "customer_flag", "cliente", "ja_cliente", "já_cliente"],
    "status": ["status", "situation", "situacao", "situação"],
    "loyal": ["loyal", "fiel", "cliente_fiel"],
}
COL: Dict[str, Optional[str]] = {k: None for k in SYNONYMS.keys()}

def _lower(s: Optional[str]) -> Optional[str]:
    return s.lower() if isinstance(s, str) else s

def _load_colmap() -> Dict[str, Optional[str]]:
    global COL
    cols = []
    try:
        conn = get_conn()
        cur = conn.cursor()
        cur.execute("PRAGMA table_info(clients)")
        cols = [_lower(r["name"]) for r in cur.fetchall()]
        conn.close()
    except Exception:
        pass
    colmap: Dict[str, Optional[str]] = {k: None for k in SYNONYMS.keys()}
    for key, names in SYNONYMS.items():
        for nm in names:
            if nm in cols:
                colmap[key] = nm
                break
    if not colmap["id"] and "id" in cols:
        colmap["id"] = "id"
    COL = colmap
    return colmap

def _value_from(d_lower: Dict[str, Any], cand: List[Optional[str]]):
    for c in cand:
        if c and c in d_lower and d_lower[c] is not None:
            return d_lower[c]
    return None

def normalize_row(d: Dict[str, Any]) -> Dict[str, Any]:
    d_lower = {str(k).lower(): v for k, v in d.items()}
    out: Dict[str, Any] = {}
    out["id"] = _value_from(d_lower, [COL.get("id")])
    out["C. Code"] = _value_from(d_lower, [COL.get("ccode")])
    out["Customer Name"] = _value_from(d_lower, [COL.get("customer_name")])
    out["Name of Contact"] = _value_from(d_lower, [COL.get("contact_name")])
    out["Email"] = _value_from(d_lower, [COL.get("email")])
    out["Phone"] = _value_from(d_lower, [COL.get("phone")])
    out["City"] = _value_from(d_lower, [COL.get("city")])
    out["State"] = _value_from(d_lower, [COL.get("state")])
    out["country"] = _value_from(d_lower, [COL.get("country")])
    out["Salesman"] = _value_from(d_lower, [COL.get("salesman")])
    out["Time Zone"] = _value_from(d_lower, [COL.get("timezone")])
    out["Yearly Volume"] = _value_from(d_lower, [COL.get("yearly_volume")])
    out["Last Call"] = _value_from(d_lower, [COL.get("last_call")])
    out["Next Call"] = _value_from(d_lower, [COL.get("next_call")])
    out["obs"] = _value_from(d_lower, [COL.get("obs")])
    out["Is Customer"] = _value_from(d_lower, [COL.get("is_customer")])
    out["Status"] = _value_from(d_lower, [COL.get("status")])
    out["Loyal"] = _value_from(d_lower, [COL.get("loyal")])
    return out

_load_colmap()

def _boolish(v) -> bool:
    if v is None: return False
    if isinstance(v, (int, float)): return int(v) != 0
    s = str(v).strip().lower()
    if s in {"1","true","yes","y","sim"}: return True
    if s in {"0","false","no","n","não","nao"}: return False
    return any(tok in s for tok in ["customer","cliente"])

# -------------------- CLIENTS API (filtros preservados) --------------------
@app.get("/api/clients")
def api_clients(
    search: Optional[str] = None,
    state: Optional[str] = None,
    only_customers: bool = False,
    exclude_mailchimp: bool = False,
    exclude_closed: bool = False,
    exclude_inactive: bool = False,
    exclude_duplicate: bool = False,
    exclude_keywords: Optional[str] = None,
):
    if not os.path.exists(DB_PATH):
        return {"count": 0, "items": [], "visible": 0, "visible_customers": 0}
    conn = get_conn()
    cur = conn.cursor()
    try:
        cur.execute("SELECT * FROM clients")
        rows = [dict(r) for r in cur.fetchall()]
    except Exception as e:
        conn.close()
        raise HTTPException(status_code=500, detail=f"Erro lendo clients: {e}")

    notes_map = defaultdict(str)
    try:
        cur.execute("SELECT client_id, content FROM notes")
        for cid, content in cur.fetchall():
            if cid is not None and content:
                notes_map[int(cid)] += " " + str(content).lower()
    except Exception:
        pass
    conn.close()

    items: List[Dict[str, Any]] = []
    for r in rows:
        nr = normalize_row(r)
        cid = nr.get("id")

        if search:
            s = search.lower()
            hay = " ".join([
                str(nr.get('Customer Name') or ''),
                str(nr.get('Name of Contact') or ''),
                str(nr.get('City') or ''),
                str(nr.get('Email') or ''),
                str(nr.get('Phone') or ''),
                str(nr.get('Salesman') or ''),
                str(nr.get('Status') or ''),
            ]).lower()
            if s not in hay:
                continue

        if exclude_keywords:
            toks = [t.strip().lower() for t in exclude_keywords.split(",") if t.strip()]
            hay = " ".join([str(v or "") for v in nr.values()]).lower()
            if any(t in hay for t in toks):
                continue

        def hit(token: str) -> bool:
            token = token.lower()
            pool = [
                nr.get("Status"),
                nr.get("Last Call"),
                nr.get("Next Call"),
                nr.get("obs"),
                nr.get("Email"),
                nr.get("Customer Name"),
                nr.get("Salesman"),
            ]
            if any(token in str(v or "").lower() for v in pool):
                return True
            if cid is not None and token in notes_map.get(int(cid), ""):
                return True
            return False

        if exclude_mailchimp and hit("mailchimp"):
            continue
        if exclude_closed and hit("closed"):
            continue
        if exclude_inactive and hit("inactive"):
            continue
        if exclude_duplicate and hit("duplicate"):
            continue

        if only_customers:
            if not (_boolish(nr.get("Is Customer")) or nr.get("C. Code")):
                continue

        items.append(nr)

    if state:
        items = [x for x in items if (str(x.get("State") or "").upper() == state.upper())]

    total_visible = len(items)
    visible_customers = sum(1 for x in items if (_boolish(x.get("Is Customer")) or x.get("C. Code")))

    return {"count": total_visible, "items": items, "visible": total_visible, "visible_customers": visible_customers}

@app.get("/api/client/{client_id}")
def api_client(client_id: int):
    if not os.path.exists(DB_PATH):
        raise HTTPException(status_code=404, detail="DB not found")
    conn = get_conn()
    cur = conn.cursor()
    cur.execute('SELECT * FROM clients WHERE "id" = :v', {"v": client_id})
    row = cur.fetchone()
    if row:
        d = dict(row); conn.close(); return normalize_row(d)
    cur.execute('SELECT * FROM clients WHERE "code" = :v', {"v": client_id})
    row = cur.fetchone()
    conn.close()
    if row:
        return normalize_row(dict(row))
    raise HTTPException(status_code=404, detail="Customer not found")

# -------------------- NOTES --------------------
@app.get("/api/notes")
def list_notes(client_id: Optional[int] = Query(None)):
    if not os.path.exists(DB_PATH):
        return {"count": 0, "items": []}
    conn = get_conn()
    cur = conn.cursor()
    if client_id:
        cur.execute("SELECT * FROM notes WHERE client_id=:id ORDER BY id DESC", {"id": client_id})
    else:
        cur.execute("SELECT * FROM notes ORDER BY id DESC")
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return {"count": len(rows), "items": rows}

@app.post("/api/notes")
def add_note(client_id: int = Form(...), content: str = Form(...)):
    conn = get_conn()
    cur = conn.cursor()
    created_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    try:
        cur.execute(
            "INSERT INTO notes (client_id, content, created_at) VALUES (?,?,?)",
            (client_id, content, created_at)
        )
        conn.commit()
        note_id = cur.lastrowid
        print(f"[NOTE ADDED] id={note_id}, client_id={client_id}, created_at={created_at}")
        return {"ok": True, "id": note_id, "created_at": created_at}
    except Exception as e:
        print("[DB ERROR - add_note]", e)
        return {"ok": False, "error": str(e)}
    finally:
        conn.close()


# -------------------- CALL PLANNER (NOVO) --------------------
from fastapi.responses import HTMLResponse
from fastapi import Form
from datetime import datetime

# 1. Página do planner
@app.get("/callplanner", response_class=HTMLResponse)
def callplanner_page(request: Request):
    # Usa o mesmo diretório de templates já configurado
    return templates.TemplateResponse("callplanner.html", {"request": request})

# 2. API: somente clientes com Next Call preenchido (ordenados)
@app.get("/api/callplanner")
def api_callplanner():
    conn = get_conn()
    cur = conn.cursor()
    # Atenção: colunas com espaços precisam de aspas duplas
    cur.execute('SELECT id, customer_name, salesman, "Last Call", "Next Call" FROM Clients WHERE "Next Call" IS NOT NULL AND TRIM("Next Call") <> ""')
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()

    # Normaliza e ordena por data de "Next Call"
    def parse_dt(s):
        if not s:
            return None
        s = str(s).strip()
        for fmt in ("%Y-%m-%d", "%Y-%m-%d %H:%M:%S", "%m/%d/%Y", "%d/%m/%Y"):
            try:
                return datetime.strptime(s, fmt)
            except Exception:
                pass
        return None

    for r in rows:
        r["_next_dt"] = parse_dt(r.get("Next Call"))
    rows = [r for r in rows if r["_next_dt"] is not None]
    rows.sort(key=lambda r: r["_next_dt"])

    # Retorna enxuto para o planner
    return {
        "count": len(rows),
        "items": [
            {
                "id": r["id"],
                "customer_name": r["customer_name"],
                "salesman": r.get("salesman"),
                "last_call": r.get("Last Call"),
                "next_call": r.get("Next Call"),
            }
            for r in rows
        ]
    }

# 3. API: atualizar datas de Last/Next Call a partir da página do cliente
@app.post("/api/update_call_dates")
def update_call_dates(
    client_id: int = Form(...),
    last_call: str = Form(None),
    next_call: str = Form(None),
):
    # Aceita formatos "YYYY-MM-DD" (do <input type="date">) ou mantém como veio
    def normalize(v: str | None):
        if not v: 
            return None
        v = v.strip()
        if not v:
            return None
        # já vem como YYYY-MM-DD do <input type="date">; mantenho assim
        return v

    last_call_v = normalize(last_call)
    next_call_v = normalize(next_call)

    conn = get_conn()
    cur = conn.cursor()
    # Atualiza apenas os campos enviados
    if last_call_v is not None and next_call_v is not None:
        cur.execute('UPDATE Clients SET last_call=?, next_call=? WHERE id=?', (last_call_v, next_call_v, client_id))

    elif last_call_v is not None:
        cur.execute('UPDATE Clients SET "Last Call"=? WHERE id=?', (last_call_v, client_id))
    elif next_call_v is not None:
        cur.execute('UPDATE Clients SET "Next Call"=? WHERE id=?', (next_call_v, client_id))
    conn.commit()
    conn.close()
    return {"ok": True}

