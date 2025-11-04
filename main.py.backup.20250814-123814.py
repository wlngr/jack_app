
import os
import sqlite3
from datetime import datetime, date, timedelta
from typing import Dict, Any, List, Optional

from fastapi import FastAPI, Query, HTTPException, Form, Body, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

APP_DIR = os.path.dirname(os.path.abspath(__file__))
TEMPLATES_DIR = os.path.join(APP_DIR, "templates")
STATIC_DIR = os.path.join(APP_DIR, "static")
DB_PATH = os.environ.get("JACK_DB") or os.path.join(APP_DIR, "clients.db")

app = FastAPI(title="Sales Manager 2.0")

# Static & templates
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
templates = Jinja2Templates(directory=TEMPLATES_DIR)

def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def qid(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'

# ---------- Dynamic clients column mapping ----------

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
    "months": ["months", "meses"],
    "is_customer": ["is_customer","existing_customer","current_customer","customer_flag","cliente","ja_cliente","já_cliente"],
}

COL: Dict[str, Optional[str]] = {k: None for k in SYNONYMS.keys()}

def lower(s: Optional[str]) -> Optional[str]:
    return s.lower() if isinstance(s, str) else s

def load_clients_colmap() -> Dict[str, Optional[str]]:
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

def value_from(row: Dict[str, Any], candidates: List[Optional[str]]) -> Optional[str]:
    for c in candidates:
        if c and c in row and row[c] is not None:
            return row[c]
    return None

def normalize_row(d: Dict[str, Any]) -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    out["id"] = value_from(d, [COL.get("id")])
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
    return out

def row_to_dict(row: sqlite3.Row) -> Dict[str, Any]:
    return {lower(k): row[k] for k in row.keys()}

def has_token(v: Optional[str], token: str) -> bool:
    if not v: return False
    s = str(v).lower().replace(" ", "").replace("-", "").replace("_", "")
    return token in s

def boolish(v) -> bool:
    if v is None: return False
    if isinstance(v, (int, float)): return int(v) != 0
    s = str(v).strip().lower()
    return s in {"1","true","yes","y","sim","customer","cliente"}

# preload mapping
load_clients_colmap()

# ---------- UI routes ----------

@app.get("/", response_class=HTMLResponse)
def root(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})

@app.get("/index", response_class=HTMLResponse)
def index(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})

@app.get("/client/{client_id}", response_class=HTMLResponse)
def client_detail(request: Request, client_id: int):
    return templates.TemplateResponse("client.html", {"request": request, "client_id": client_id})

@app.get("/calls", response_class=HTMLResponse)
def calls_page(request: Request):
    return templates.TemplateResponse("calls.html", {"request": request})

# ---------- Clients API ----------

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
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT * FROM clients")
    rows = [row_to_dict(r) for r in cur.fetchall()]
    conn.close()

    items = []
    for r in rows:
        nr = normalize_row(r)

        if search:
            s = search.lower()
            hay = f"{nr.get('Customer Name','')} {nr.get('City','')} {nr.get('Email','')} {nr.get('Phone','')}".lower()
            if s not in hay:
                continue

        if state and (nr.get("State") or "").upper() != state.upper():
            continue

        if exclude_keywords:
            toks = [t.strip().lower() for t in (exclude_keywords or "").split(",") if t.strip()]
            hay = " ".join([str(v or "") for v in nr.values()]).lower()
            if any(t in hay for t in toks):
                continue

        lastc = nr.get("Last Call") or ""
        nextc = nr.get("Next Call") or ""
        if exclude_mailchimp and (has_token(lastc, "mailchimp") or has_token(nextc, "mailchimp")):
            continue
        if exclude_closed and (has_token(lastc, "closed") or has_token(nextc, "closed")):
            continue
        if exclude_inactive and (has_token(lastc, "inactive") or has_token(nextc, "inactive")):
            continue
        if exclude_duplicate and (has_token(lastc, "duplicate") or has_token(nextc, "duplicate")):
            continue

        if only_customers:
            ic = nr.get("Is Customer")
            if not boolish(ic):
                continue

        items.append(nr)

    return {"count": len(items), "items": items}

@app.get("/api/client/{client_id}")
def get_client(client_id: int):
    colmap = COL or load_clients_colmap()
    conn = get_conn()
    cur = conn.cursor()

    if colmap.get("id"):
        cur.execute(f"SELECT * FROM clients WHERE {qid(colmap['id'])} = :v", {"v": client_id})
        row = cur.fetchone()
        if row:
            d = row_to_dict(row)
            conn.close()
            return normalize_row(d)

    if colmap.get("ccode"):
        cur.execute(f"SELECT * FROM clients WHERE {qid(colmap['ccode'])} = :v", {"v": client_id})
        row = cur.fetchone()
        if row:
            d = row_to_dict(row)
            conn.close()
            return normalize_row(d)

    conn.close()
    raise HTTPException(status_code=404, detail="Customer not found.")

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

# ---------- Notes (adaptive) ----------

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
    if "id" in cols: sels.append("id AS id")
    else: sels.append("rowid AS id")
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
    if not cols: raise Exception("table 'notes' not found")
    fields: List[str] = []; placeholders: List[str] = []; params: Dict[str, Any] = {}
    if "client_id" in cols: fields.append("client_id"); placeholders.append(":client_id"); params["client_id"] = client_id
    if "content" in cols: fields.append("content"); placeholders.append(":content"); params["content"] = content
    else: raise Exception("column 'content' not found in notes table")
    if "created_at" in cols: fields.append("created_at"); placeholders.append(":created_at"); params["created_at"] = now
    elif "timestamp" in cols: fields.append("timestamp"); placeholders.append(":timestamp"); params["timestamp"] = now
    sql = f"INSERT INTO notes ({', '.join(fields)}) VALUES ({', '.join(placeholders)})"
    cur.execute(sql, params)

def notes_update(cur, note_id: int, content: str, now: str):
    cols = notes_columns()
    sets: List[str] = []; params: Dict[str, Any] = {"id": note_id}
    if "content" in cols: sets.append("content = :content"); params["content"] = content
    if "updated_at" in cols: sets.append("updated_at = :updated_at"); params["updated_at"] = now
    if not sets: raise Exception("no updatable columns in notes table")
    where = "id = :id" if "id" in cols else "rowid = :id"
    sql = f"UPDATE notes SET {', '.join(sets)} WHERE {where}"
    cur.execute(sql, params)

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

# ---------- Call Planner ----------

DATE_FORMATS = [
    "%Y-%m-%d", "%d/%m/%Y", "%m/%d/%Y", "%Y/%m/%d",
    "%Y-%m-%d %H:%M:%S", "%d/%m/%Y %H:%M:%S", "%m/%d/%Y %H:%M:%S"
]

def parse_date_str(s: Optional[str]) -> Optional[date]:
    if not s: return None
    t = str(s).strip()
    low = t.lower()
    if any(tok in low for tok in ["closed", "mailchimp", "inactive", "duplicate", "do not call", "dnc"]):
        return None
    if low in {"today","hoje"}: return date.today()
    if low in {"tomorrow","amanha","amanhã"}: return date.today() + timedelta(days=1)
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(t, fmt).date()
        except Exception:
            continue
    return None

def daterange(start: date, days: int):
    for i in range(days):
        yield start + timedelta(days=i)

@app.get("/api/calls")
def api_calls(
    start: Optional[str] = Query(None, description="YYYY-MM-DD (default: today)"),
    days: int = 14,
    search: Optional[str] = None,
    state: Optional[str] = None,
    exclude_mailchimp: bool = False,
    exclude_closed: bool = False,
    exclude_inactive: bool = False,
    exclude_duplicate: bool = False,
    exclude_keywords: Optional[str] = None,
):
    try:
        start_date = datetime.strptime(start, "%Y-%m-%d").date() if start else date.today()
    except Exception:
        start_date = date.today()
    if days <= 0: days = 14
    end_date = start_date + timedelta(days=days-1)

    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT * FROM clients")
    rows = [row_to_dict(r) for r in cur.fetchall()]
    conn.close()

    groups: Dict[str, List[Dict[str, Any]]] = {d.isoformat(): [] for d in daterange(start_date, days)}
    overdue: List[Dict[str, Any]] = []
    nodate: List[Dict[str, Any]] = []

    for r in rows:
        c = normalize_row(r)

        if search:
            s = search.lower()
            hay = f"{c.get('Customer Name','')} {c.get('City','')} {c.get('Email','')} {c.get('Phone','')}".lower()
            if s not in hay:
                continue
        if state and (c.get("State") or "").upper() != state.upper():
            continue
        if exclude_keywords:
            toks = [t.strip().lower() for t in (exclude_keywords or '').split(',') if t.strip()]
            hay = ' '.join([str(v or '') for v in c.values()]).lower()
            if any(t in hay for t in toks):
                continue

        lastc = c.get("Last Call") or ""
        nextc = c.get("Next Call") or ""
        if exclude_mailchimp and (has_token(lastc,"mailchimp") or has_token(nextc,"mailchimp")):
            continue
        if exclude_closed and (has_token(lastc,"closed") or has_token(nextc,"closed")):
            continue
        if exclude_inactive and (has_token(lastc,"inactive") or has_token(nextc,"inactive")):
            continue
        if exclude_duplicate and (has_token(lastc,"duplicate") or has_token(nextc,"duplicate")):
            continue

        nd = parse_date_str(nextc)
        if not nd:
            nodate.append(c)
            continue

        if nd < start_date:
            overdue.append(c)
        elif nd > end_date:
            continue
        else:
            groups[nd.isoformat()].append(c)

    def label_for(d: date) -> str:
        today = date.today()
        if d == today: return f"Today ({d.strftime('%b %d')})"
        if d == today + timedelta(days=1): return f"Tomorrow ({d.strftime('%b %d')})"
        return d.strftime("%a, %b %d")

    ordered = []
    for d in daterange(start_date, days):
        key = d.isoformat()
        ordered.append({"date": key, "label": label_for(d), "count": len(groups[key]), "items": groups[key]})
    return {
        "start": start_date.isoformat(),
        "days": days,
        "groups": ordered,
        "overdue": {"count": len(overdue), "items": overdue},
        "nodate": {"count": len(nodate), "items": nodate},
    }

# ---------- Debug & health ----------

@app.get("/debug/whereami")
def whereami():
    return {
        "main_file": __file__,
        "app_dir": APP_DIR,
        "templates_dir": TEMPLATES_DIR,
        "static_dir": STATIC_DIR,
        "db_path": DB_PATH,
    }

@app.get("/debug/version")
def version():
    return {"version": "v4.6 — calls planner (drop-in) + customers flag + adaptive notes"}

@app.get("/healthz")
def healthz():
    return {"ok": True}
