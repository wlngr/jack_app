import os
import sqlite3
from datetime import datetime
from typing import Dict, Any, List, Optional
from collections import defaultdict

from fastapi import FastAPI, Query, HTTPException, Form, Body
from fastapi.responses import HTMLResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi import Request

APP_DIR = os.path.dirname(os.path.abspath(__file__))
TEMPLATES_DIR = os.path.join(APP_DIR, "templates")
STATIC_DIR = os.path.join(APP_DIR, "static")

# Accept both JACKAPP_DB (new) and JACK_DB (legacy). Fallback: local clients.db
DB_PATH = (
    os.environ.get("JACKAPP_DB")
    or os.environ.get("JACK_DB")
    or os.path.join(APP_DIR, "clients.db")
)

print(f"[main] Using SQLite file: {os.path.abspath(DB_PATH)}")

app = FastAPI(title="Jack App")

# Static & templates
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
templates = Jinja2Templates(directory=TEMPLATES_DIR)

def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def qid(name: str) -> str:
    # Quote identifier for SQLite safely
    return '"' + name.replace('"', '""') + '"'

# ---------- Dynamic clients column mapping ----------

SYNONYMS: Dict[str, List[str]] = {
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
    "months": ["months", "meses"],
    "is_customer": ["is_customer","existing_customer","current_customer","customer_flag","cliente","ja_cliente","já_cliente"],
    "status": ["status", "situation", "situacao", "situação"],
    "loyal": ["loyal", "fiel", "cliente_fiel"]
}

COL: Dict[str, Optional[str]] = {k: None for k in SYNONYMS.keys()}

def lower(s: Optional[str]) -> Optional[str]:
    return s.lower() if isinstance(s, str) else s

def load_clients_colmap() -> Dict[str, Optional[str]]:
    """Inspect 'clients' and map known columns by synonyms."""
    global COL
    conn = get_conn()
    cur = conn.cursor()
    try:
        cur.execute("PRAGMA table_info(clients)")
        cols = [lower(r["name"]) for r in cur.fetchall()]
    finally:
        conn.close()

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

def value_from(row: Dict[str, Any], candidates: List[Optional[str]]) -> Optional[Any]:
    for c in candidates:
        if c and c in row and row[c] is not None:
            return row[c]
    return None

def normalize_row(d: Dict[str, Any]) -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    out["id"] = value_from(d, [COL.get("id")])  # raw id (may be None)
    out["C. Code"] = value_from(d, [COL.get("ccode")])
    out["Customer Name"] = value_from(d, [COL.get("customer_name")])
    out["Name of Contact"] = value_from(d, [COL.get("contact_name")])
    out["Email"] = value_from(d, [COL.get("email")])
    out["Phone"] = value_from(d, [COL.get("phone")])
    out["City"] = value_from(d, [COL.get("city")])
    out["State"] = value_from(d, [COL.get("state")])
    out["country"] = value_from(d, [COL.get("country")])
    out["Salesman"] = value_from(d, [COL.get("salesman")])
    out["Time Zone"] = value_from(d, [COL.get("timezone")])
    out["Yearly Volume"] = value_from(d, [COL.get("yearly_volume")])
    out["Last Call"] = value_from(d, [COL.get("last_call")])
    out["Next Call"] = value_from(d, [COL.get("next_call")])
    out["obs"] = value_from(d, [COL.get("obs")])
    out["Is Customer"] = value_from(d, [COL.get("is_customer")])
    out["Status"] = value_from(d, [COL.get("status")])
    out["Loyal"] = value_from(d, [COL.get("loyal")])
    return out

def row_to_dict(row: sqlite3.Row) -> Dict[str, Any]:
    return {lower(k): row[k] for k in row.keys()}

def norm_token(s: Optional[str]) -> str:
    return (str(s or "")).lower().replace(" ", "").replace("-", "").replace("_", "")

def has_token(v: Optional[str], token: str) -> bool:
    if v is None:
        return False
    return token in norm_token(v)

def boolish(v) -> bool:
    if v is None:
        return False
    if isinstance(v, (int, float)):
        return int(v) != 0
    s = str(v).strip().lower()
    if s in {"1","true","yes","y","sim"}:
        return True
    if s in {"0","false","no","n","não","nao"}:
        return False
    # substring heuristic
    ns = s.replace(" ", "").replace("_",""),
    return any(tok in s for tok in ["customer","cliente"])

# Preload mapping
try:
    load_clients_colmap()
except Exception as _e:
    print("[main] Warning: couldn't map columns yet; try after DB init.")

# ---------- Routes: UI ----------

@app.get("/", response_class=HTMLResponse)
def root(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})

@app.get("/index", response_class=HTMLResponse)
def index(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})

@app.get("/favicon.ico")
def favicon():
    # avoid noisy 404
    return Response(status_code=204)

@app.get("/client/{client_id}", response_class=HTMLResponse)
def client_detail(request: Request, client_id: int):
    # Frontend JS consumes /api/client/{id}; here we only serve the template
    return templates.TemplateResponse("client.html", {"request": request, "client_id": client_id})

# ---------- API: clients ----------

@app.get("/api/clients")
def list_clients(
    search: Optional[str] = None,
    state: Optional[str] = None,
    only_customers: bool = False,
    exclude_mailchimp: bool = False,
    exclude_closed: bool = False,
    exclude_inactive: bool = False,
    exclude_duplicate: bool = False,
    exclude_keywords: Optional[str] = None,
):
    colmap = COL or load_clients_colmap()

    try:
        conn = get_conn()
        cur = conn.cursor()
        cur.execute("SELECT * FROM clients")
        rows = [row_to_dict(r) for r in cur.fetchall()]
        # Preload notes (optional)
        notes_map = defaultdict(str)
        try:
            cur.execute("SELECT client_id, content FROM notes")
            for cid, content in cur.fetchall():
                if cid is not None and content:
                    notes_map[int(cid)] += " " + str(content).lower()
        except Exception:
            pass
        conn.close()
    except sqlite3.OperationalError as e:
        raise HTTPException(status_code=500, detail=f"Erro lendo tabela 'clients': {e}")

    items = []
    for r in rows:
        nr = normalize_row(r)
        cid = nr.get("id")

        # Text search
        if search:
            s = search.lower()
            hay = " ".join([
                str(nr.get('Customer Name', '') or ''),
                str(nr.get('Name of Contact','') or ''),
                str(nr.get('City','') or ''),
                str(nr.get('Email','') or ''),
                str(nr.get('Phone','') or ''),
                str(nr.get('Salesman','') or ''),
                str(nr.get('Status','') or ''),
            ]).lower()
            if s not in hay:
                continue

        # Arbitrary exclude keywords (comma-separated)
        if exclude_keywords:
            toks = [t.strip().lower() for t in exclude_keywords.split(",") if t.strip()]
            hay = " ".join([str(v or "") for v in nr.values()]).lower()
            if any(t in hay for t in toks):
                continue

        # Exclusion flags via multiple fields + notes
        def token_hit(token: str) -> bool:
            token = token.lower()
            fields = [
                nr.get("Status"),
                nr.get("Last Call"),
                nr.get("Next Call"),
                nr.get("obs"),
                nr.get("Email"),
                nr.get("Customer Name"),
                nr.get("Salesman"),
            ]
            if any(token in (str(f or "").lower()) for f in fields):
                return True
            if cid is not None and token in notes_map.get(int(cid), ""):
                return True
            if any(has_token(f, token) for f in fields if f):
                return True
            return False

        if exclude_mailchimp and token_hit("mailchimp"):
            continue
        if exclude_closed and token_hit("closed"):
            continue
        if exclude_inactive and token_hit("inactive"):
            continue
        if exclude_duplicate and token_hit("duplicate"):
            continue

        # only_customers: use column if present, otherwise heuristic by having a code
        if only_customers:
            ic = nr.get("Is Customer")
            if not boolish(ic):
                if not nr.get("C. Code"):
                    continue

        items.append(nr)

    if state:
        items = [x for x in items if (str(x.get("State") or "").upper() == state.upper())]

    return {"count": len(items), "items": items}

@app.get("/api/client/{client_id}")
def get_client(client_id: int):
    colmap = COL or load_clients_colmap()
    conn = get_conn()
    cur = conn.cursor()

    # Try by id
    if colmap.get("id"):
        cur.execute(f"SELECT * FROM clients WHERE {qid(colmap['id'])} = :v", {"v": client_id})
        row = cur.fetchone()
        if row:
            d = row_to_dict(row)
            conn.close()
            return normalize_row(d)

    # Fallback: by code
    if colmap.get("ccode"):
        cur.execute(f"SELECT * FROM clients WHERE {qid(colmap['ccode'])} = :v", {"v": client_id})
        row = cur.fetchone()
        if row:
            d = row_to_dict(row)
            conn.close()
            return normalize_row(d)

    conn.close()
    raise HTTPException(status_code=404, detail="Customer not found.")

# ---------- API: update client ----------

@app.put("/api/client/{client_id}")
def update_client(client_id: int, payload: dict = Body(...)):
    colmap = COL or load_clients_colmap()
    mapping = {
        "customer_name": colmap.get("customer_name"),
        "contact_name": colmap.get("contact_name"),
        "city": colmap.get("city"),
        "state": colmap.get("state"),
        "phone": colmap.get("phone"),
        "email": colmap.get("email"),
        "salesman": colmap.get("salesman"),
        "last_call": colmap.get("last_call"),
        "next_call": colmap.get("next_call"),
        "obs": colmap.get("obs"),
        "is_customer": colmap.get("is_customer"),
        "status": colmap.get("status"),
        "loyal": colmap.get("loyal"),
    }
    updates: Dict[str, Any] = {}
    for k, col in mapping.items():
        if col and k in payload:
            updates[col] = payload[k]

    if not updates:
        return {"updated": 0, "detail": "No updatable fields provided."}

    set_clause = ", ".join(f"{qid(col)} = :{col}" for col in updates)
    params = {col: updates[col] for col in updates}
    params["id"] = client_id

    conn = get_conn()
    cur = conn.cursor()
    affected = 0
    if COL.get("id"):
        cur.execute(f"UPDATE clients SET {set_clause} WHERE {qid(COL['id'])} = :id", params)
        affected = cur.rowcount
    if affected == 0 and COL.get("ccode"):
        cur.execute(f"UPDATE clients SET {set_clause} WHERE {qid(COL['ccode'])} = :id", params)
        affected = cur.rowcount

    conn.commit()
    conn.close()
    return {"updated": affected, "set": updates}

# ---------- Notes helpers (adaptive schema) ----------

def notes_columns() -> set:
    try:
        conn = get_conn()
        cur = conn.cursor()
        cur.execute("PRAGMA table_info(notes)")
        cols = {row["name"].lower() for row in cur.fetchall()}
        conn.close()
        return cols
    except Exception:
        return set()

def notes_select_sql() -> str:
    cols = notes_columns()
    sels: List[str] = []
    if "id" in cols:
        sels.append("id AS id")
    else:
        sels.append("rowid AS id")
    if "client_id" in cols: sels.append("client_id AS client_id")
    else: sels.append("NULL AS client_id")
    if "content" in cols: sels.append("content AS content")
    else: sels.append("NULL AS content")
    if "created_at" in cols: sels.append("created_at AS created_at")
    elif "timestamp" in cols: sels.append("timestamp AS created_at")
    else: sels.append("'' AS created_at")
    if "updated_at" in cols: sels.append("updated_at AS updated_at")
    else: sels.append("'' AS updated_at")
    return "SELECT " + ", ".join(sels) + " FROM notes"

def notes_insert(cur, client_id: Optional[int], content: str, now: str):
    cols = notes_columns()
    if not cols:
        raise Exception("table 'notes' not found")
    fields: List[str] = []
    placeholders: List[str] = []
    params: Dict[str, Any] = {}

    if "client_id" in cols:
        fields.append("client_id"); placeholders.append(":client_id"); params["client_id"] = client_id
    if "content" in cols:
        fields.append("content"); placeholders.append(":content"); params["content"] = content
    else:
        raise Exception("column 'content' not found in notes table")
    if "created_at" in cols:
        fields.append("created_at"); placeholders.append(":created_at"); params["created_at"] = now
    elif "timestamp" in cols:
        fields.append("timestamp"); placeholders.append(":timestamp"); params["timestamp"] = now

    sql = f"INSERT INTO notes ({', '.join(fields)}) VALUES ({', '.join(placeholders)})"
    cur.execute(sql, params)

def notes_update(cur, note_id: int, content: str, now: str):
    cols = notes_columns()
    sets: List[str] = []
    params: Dict[str, Any] = {"id": note_id}

    if "content" in cols:
        sets.append("content = :content"); params["content"] = content
    if "updated_at" in cols:
        sets.append("updated_at = :updated_at"); params["updated_at"] = now
    if not sets:
        raise Exception("no updatable columns in notes table")

    where = "id = :id" if "id" in cols else "rowid = :id"
    sql = f"UPDATE notes SET {', '.join(sets)} WHERE {where}"
    cur.execute(sql, params)

# ---------- API: notes ----------

@app.get("/api/notes")
def list_notes(client_id: Optional[int] = Query(None)):
    conn = get_conn()
    cur = conn.cursor()
    sql = notes_select_sql()
    if client_id is None:
        sql = sql + " ORDER BY id DESC"
        cur.execute(sql)
    else:
        sql = sql + " WHERE client_id = :cid ORDER BY id DESC"
        try:
            cur.execute(sql, {"cid": client_id})
        except sqlite3.OperationalError:
            # If client_id column doesn't exist, ignore filter
            sql = notes_select_sql() + " ORDER BY id DESC"
            cur.execute(sql)
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return {"count": len(rows), "items": rows}

@app.post("/api/notes")
def add_note(client_id: Optional[int] = Form(None), content: str = Form(...)):
    if not content.strip():
        raise HTTPException(status_code=400, detail="Note content cannot be empty.")
    try:
        conn = get_conn()
        cur = conn.cursor()
        now = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
        notes_insert(cur, client_id, content.strip(), now)
        conn.commit()
        note_id = cur.lastrowid
        conn.close()
        return {"id": note_id, "client_id": client_id, "content": content.strip(), "created_at": now}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to add note: {e}")

@app.put("/api/notes/{note_id}")
def update_note(note_id: int, content: str = Form(...)):
    if not content.strip():
        raise HTTPException(status_code=400, detail="Note content cannot be empty.")
    try:
        conn = get_conn()
        cur = conn.cursor()
        now = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
        notes_update(cur, note_id, content.strip(), now)
        conn.commit()
        updated = cur.rowcount
        conn.close()
        return {"updated": updated}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to update note: {e}")

# ---------- Debug / Admin ----------

@app.get("/api/dbinfo")
def api_dbinfo():
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("PRAGMA database_list;")
    dblist = cur.fetchall()
    sqlite_path = dblist[0][2] if dblist else os.path.abspath(DB_PATH)

    cur.execute("PRAGMA table_info(clients)")
    client_cols = [dict(r) for r in cur.fetchall()]
    try:
        cur.execute("SELECT COUNT(*) FROM clients")
        total_clients = cur.fetchone()[0]
    except Exception as e:
        total_clients = f"erro: {e}"

    try:
        cur.execute("PRAGMA table_info(notes)")
        notes_cols = [dict(r) for r in cur.fetchall()]
    except Exception:
        notes_cols = []

    conn.close()
    return {
        "env_JACKAPP_DB": os.environ.get("JACKAPP_DB"),
        "env_JACK_DB": os.environ.get("JACK_DB"),
        "resolved_DB_PATH": os.path.abspath(DB_PATH),
        "sqlite_path": sqlite_path,
        "clients_count": total_clients,
        "clients_columns": client_cols,
        "notes_columns": notes_cols,
        "COL": COL,
    }

@app.post("/api/reload_colmap")
def reload_colmap():
    m = load_clients_colmap()
    return {"reloaded": True, "COL": m}

@app.get("/debug/version")
def version():
    return {"version": "v4.4 filters+notes tokens + customers heuristic"}

@app.get("/healthz")
def healthz():
    return {"ok": True}
