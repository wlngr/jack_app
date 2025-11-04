import sqlite3
from pathlib import Path
from datetime import datetime, date, timedelta
from fastapi import FastAPI, Request, HTTPException, Query
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

# ================== Setup ==================
BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "clients.db"
TEMPLATES_DIR = BASE_DIR / "templates"
STATIC_DIR = BASE_DIR / "static"

app = FastAPI(title="Jack App — Stable Filters v11")
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))

# ============== Helpers (DB/normalize) ==============
def rows_to_dicts(cur, rows):
    cols = [d[0] for d in cur.description]
    return [dict(zip(cols, r)) for r in rows]

def norm(v):
    return str(v or "").strip().lower()

def getv(c: dict, *keys, default=""):
    for k in keys:
        if k in c and c[k] is not None:
            return c[k]
    return default

# ---- Dates (US first, ISO fallback) ----
_US = "%m/%d/%Y"
_ISO = "%Y-%m-%d"

def parse_date_any(s):
    if not s:
        return None
    s = str(s).strip()
    for fmt in (_US, _ISO):
        try:
            return datetime.strptime(s, fmt).date()
        except Exception:
            pass
    try:
        return datetime.fromisoformat(s).date()
    except Exception:
        return None

def to_us(d: date | None):
    return d.strftime(_US) if d else ""

def status_color(last_call, next_call):
    today = date.today()
    nd = parse_date_any(next_call)
    if not nd:
        return "yellow"
    if nd < today:
        return "red"
    if nd <= today + timedelta(days=7):
        return "yellow"
    return "green"

# ---- Flexible boolish for "only_customers" ----
TRUEY = {"1","true","yes","y","sim","cliente","ativo"}

def is_true(v):
    return norm(v) in TRUEY

# ---- Semantic matcher like in the backup ----
def hit(c: dict, keyword: str):
    kw = norm(keyword)
    for v in c.values():
        if v is None:
            continue
        if kw in norm(v):
            return True
    return False

# ================== PAGES ==================
@app.get("/", response_class=HTMLResponse)
def page_home(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})

@app.get("/planner", response_class=HTMLResponse)
def page_planner(request: Request):
    return templates.TemplateResponse("planner.html", {"request": request})

@app.get("/client/{client_id}", response_class=HTMLResponse)
def page_client(request: Request, client_id: int):
    with sqlite3.connect(str(DB_PATH), check_same_thread=False) as conn:
        cur = conn.cursor()
        row = cur.execute('SELECT * FROM "Clients" WHERE id = ?', (client_id,)).fetchone()
        client = rows_to_dicts(cur, [row])[0] if row else None
    if not client:
        raise HTTPException(status_code=404, detail="Client not found")
    client["status_color"] = status_color(getv(client,"Last Call","last_call"),
                                          getv(client,"Next Call","next_call"))
    return templates.TemplateResponse("client.html", {"request": request, "client": client})

# ================== APIs ==================
@app.get("/api/clients")
def api_clients(
    search: str | None = Query(None, alias="search"),
    q: str | None = Query(None, alias="q"),
    state: str | None = None,
    only_customers: bool | None = None,
    exclude_mailchimp: bool | None = None,
    exclude_closed: bool | None = None,
    exclude_inactive: bool | None = None,
    exclude_duplicate: bool | None = None,
):
    term = search or q

    with sqlite3.connect(str(DB_PATH), check_same_thread=False) as conn:
        cur = conn.cursor()
        cur.execute('SELECT * FROM "Clients" ORDER BY id ASC')
        rows = cur.fetchall()
        data = rows_to_dicts(cur, rows)

    # --- Debug counters (pre-filtro) ---
    dbg_mail = sum(1 for c in data if hit(c,"mailchimp"))
    dbg_closed = sum(1 for c in data if hit(c,"closed"))
    dbg_inactive = sum(1 for c in data if hit(c,"inactive"))
    dbg_duplicate = sum(1 for c in data if hit(c,"duplicate"))
    print(f"[DEBUG] mailchimp={dbg_mail}, closed={dbg_closed}, inactive={dbg_inactive}, duplicates={dbg_duplicate}")

    # --- Filtros semânticos (backup behavior) ---
    if exclude_mailchimp:
        data = [c for c in data if not hit(c,"mailchimp")]
    if exclude_closed:
        data = [c for c in data if not hit(c,"closed")]
    if exclude_inactive:
        data = [c for c in data if not hit(c,"inactive")]
    if exclude_duplicate:
        data = [c for c in data if not hit(c,"duplicate")]

    if only_customers:
        buf = []
        for c in data:
            if is_true(getv(c,"is_customer","Is Customer","Customer","Cliente", default="0")):
                buf.append(c)
        data = buf

    if term:
        t = norm(term)
        def tv(c,k): return norm(getv(c,k,default=""))
        data = [c for c in data if t in tv(c,"customer_name") or t in tv(c,"Customer Name")
                                 or t in tv(c,"city") or t in tv(c,"City")]

    if state:
        st = norm(state)
        def sv(c): return norm(getv(c,"state","State", default=""))
        data = [c for c in data if sv(c) == st]

    # status visual para front
    for c in data:
        c["status_color"] = status_color(getv(c,"Last Call","last_call"),
                                         getv(c,"Next Call","next_call"))

    print(f"[API] Loaded {len(data)} clients (filters: only_customers={only_customers}, exclude_mailchimp={exclude_mailchimp}, exclude_closed={exclude_closed}, exclude_inactive={exclude_inactive}, exclude_duplicate={exclude_duplicate})")
    return {"clients": data, "count": len(data)}

@app.get("/api/client/{client_id}")
def api_client(client_id: int):
    with sqlite3.connect(str(DB_PATH), check_same_thread=False) as conn:
        cur = conn.cursor()
        row = cur.execute('SELECT * FROM "Clients" WHERE id = ?', (client_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Client not found")
        data = rows_to_dicts(cur, [row])[0]
    return data

@app.post("/api/client/{client_id}/update_dates")
async def api_update_dates(client_id: int, request: Request):
    body = await request.json()
    last_call = body.get("last_call")
    next_call = body.get("next_call")

    if not last_call and not next_call:
        return JSONResponse({"ok": False, "error": "Provide last_call or next_call"}, status_code=400)

    sets, params = [], []
    if last_call is not None:
        ld = parse_date_any(last_call)
        sets.append('"Last Call" = ?')
        params.append(to_us(ld) if ld else last_call)
    if next_call is not None:
        nd = parse_date_any(next_call)
        sets.append('"Next Call" = ?')
        params.append(to_us(nd) if nd else next_call)
    params.append(client_id)

    sql = f'UPDATE "Clients" SET {", ".join(sets)} WHERE id = ?'

    with sqlite3.connect(str(DB_PATH), check_same_thread=False) as conn:
        cur = conn.cursor()
        cur.execute(sql, params)
        conn.commit()

    return {"ok": True, "id": client_id, "last_call": last_call, "next_call": next_call}

# ---- Notes ----
@app.get("/api/notes")
def api_notes(client_id: int = Query(...)):
    with sqlite3.connect(str(DB_PATH), check_same_thread=False) as conn:
        cur = conn.cursor()
        cur.execute("""
            CREATE TABLE IF NOT EXISTS notes(
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                client_id INTEGER,
                author TEXT,
                text TEXT,
                created_at TEXT DEFAULT (datetime('now'))
            )
        """)
        rows = cur.execute("SELECT * FROM notes WHERE client_id=? ORDER BY id DESC", (client_id,)).fetchall()
        data = rows_to_dicts(cur, rows)
    return data

@app.post("/api/notes")
async def api_add_note(request: Request):
    body = await request.json()
    client_id = body.get("client_id")
    text = body.get("text")
    author = body.get("author", "System")
    if not client_id or not text:
        raise HTTPException(status_code=400, detail="client_id and text are required")
    with sqlite3.connect(str(DB_PATH), check_same_thread=False) as conn:
        cur = conn.cursor()
        cur.execute("INSERT INTO notes(client_id, author, text) VALUES(?,?,?)", (client_id, author, text))
        conn.commit()
    return {"ok": True}
