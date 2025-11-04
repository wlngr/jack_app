
import os
import sqlite3
from pathlib import Path
from fastapi import FastAPI, Request, HTTPException, Query
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

BASE_DIR = Path(__file__).resolve().parent
TEMPLATES_DIR = BASE_DIR / "templates"
STATIC_DIR = BASE_DIR / "static"

app = FastAPI(title="Jack App — Sales Manager (Hybrid v7)")
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))

def get_conn():
    return sqlite3.connect(str(BASE_DIR / "clients.db"), check_same_thread=False)

def rows_to_dicts(cursor, rows):
    cols = [d[0] for d in cursor.description]
    return [dict(zip(cols, r)) for r in rows]

def normalize(v):
    return str(v or "").strip().lower()

def boolish(v):
    if v is None:
        return False
    s = normalize(v)
    return s in ("1", "true", "yes", "y", "sim", "cliente", "ativo")

@app.get("/", response_class=HTMLResponse)
def page_home(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})

@app.get("/planner", response_class=HTMLResponse)
def page_planner(request: Request):
    return templates.TemplateResponse("planner.html", {"request": request})

@app.get("/client/new", response_class=HTMLResponse)
def page_new_client(request: Request):
    return templates.TemplateResponse("new_client.html", {"request": request})

@app.get("/client/{client_id}", response_class=HTMLResponse)
def page_client(request: Request, client_id: int):
    return templates.TemplateResponse("client.html", {"request": request, "client_id": client_id})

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

    conn = get_conn()
    cur = conn.cursor()
    cur.execute('SELECT * FROM "Clients" ORDER BY id ASC')
    rows = cur.fetchall()
    data = rows_to_dicts(cur, rows)
    conn.close()

    # --- função hit(): procura termo em todas as colunas textuais ---
    def hit(c, keyword):
        kw = normalize(keyword)
        for k, v in c.items():
            if v is None:
                continue
            if kw in normalize(v):
                return True
        return False

    # --- contadores de depuração ---
    dbg_mail = sum(1 for c in data if hit(c, "mailchimp"))
    dbg_closed = sum(1 for c in data if hit(c, "closed"))
    dbg_inactive = sum(1 for c in data if hit(c, "inactive"))
    dbg_duplicate = sum(1 for c in data if hit(c, "duplicate"))
    print(f"[DEBUG] mailchimp={dbg_mail}, closed={dbg_closed}, inactive={dbg_inactive}, duplicates={dbg_duplicate}")

    # --- filtros ---
    if exclude_mailchimp:
        data = [c for c in data if not hit(c, "mailchimp")]

    if exclude_closed:
        data = [c for c in data if not hit(c, "closed")]

    if exclude_inactive:
        data = [c for c in data if not hit(c, "inactive")]

    if exclude_duplicate:
        data = [c for c in data if not hit(c, "duplicate")]

    if only_customers:
        data = [c for c in data if boolish(c.get("is_customer"))]

    # --- filtros adicionais ---
    if term:
        t = normalize(term)
        data = [c for c in data if t in normalize(str(c.get("customer_name"))) or t in normalize(str(c.get("city")))]

    if state:
        st = normalize(state)
        data = [c for c in data if normalize(str(c.get("state"))) == st]

    print(f"[API] Loaded {len(data)} clients (filters: only_customers={only_customers}, exclude_mailchimp={exclude_mailchimp}, exclude_closed={exclude_closed}, exclude_inactive={exclude_inactive}, exclude_duplicate={exclude_duplicate})")
    return {"clients": data, "count": len(data)}

@app.get("/api/client/{client_id}")
def api_client(client_id: int):
    conn = get_conn()
    cur = conn.cursor()
    row = cur.execute('SELECT * FROM "Clients" WHERE id = ?', (client_id,)).fetchone()
    if not row:
        conn.close()
        raise HTTPException(status_code=404, detail="Client not found")
    data = rows_to_dicts(cur, [row])[0]
    conn.close()
    return data

@app.get("/api/notes")
def api_notes(client_id: int = Query(...)):
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS notes(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            client_id INTEGER,
            author TEXT,
            text TEXT,
            date TEXT DEFAULT (DATE('now'))
        )
    """)
    rows = cur.execute("SELECT * FROM notes WHERE client_id=? ORDER BY id DESC", (client_id,)).fetchall()
    data = rows_to_dicts(cur, rows)
    conn.close()
    return data

@app.post("/api/notes")
async def api_add_note(request: Request):
    body = await request.json()
    client_id = body.get("client_id")
    text = body.get("text")
    author = body.get("author", "System")
    if not client_id or not text:
        raise HTTPException(status_code=400, detail="client_id and text are required")
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("INSERT INTO notes(client_id, author, text) VALUES(?,?,?)", (client_id, author, text))
    conn.commit()
    conn.close()
    return {"ok": True}

@app.post("/api/client/add")
async def api_add_client(request: Request):
    data = await request.json()
    fields = [
        "Customer Name", "Name of Contact", "Phone", "Email", "Salesman",
        "City", "State", "country", "Last Call", "Next Call",
        "Yearly Volume", "Time Zone", "obs"
    ]
    values = [data.get(f) for f in fields]
    conn = get_conn()
    cur = conn.cursor()
    try:
        cur.execute("""
            INSERT INTO "Clients" (
                "Customer Name","Name of Contact","Phone","Email","Salesman",
                "City","State","country","Last Call","Next Call",
                "Yearly Volume","Time Zone","obs"
            ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)
        """, values)
        conn.commit()
        new_id = cur.lastrowid
        return {"ok": True, "id": new_id}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))
    finally:
        conn.close()
