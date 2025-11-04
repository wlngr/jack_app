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

app = FastAPI(title="Jack App — Sales Manager")
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))

def get_conn():
    return sqlite3.connect(str(BASE_DIR / "clients.db"), check_same_thread=False)

def rows_to_dicts(cursor, rows):
    cols = [d[0] for d in cursor.description]
    return [dict(zip(cols, r)) for r in rows]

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
    sql = 'SELECT * FROM "Clients"'
    clauses = []
    params = []

    if term:
        clauses.append('(("Customer Name" LIKE ?) OR ("City" LIKE ?))')
        like = f"%{term}%"
        params.extend([like, like])

    if state:
        clauses.append('"State" = ?')
        params.append(state)

    if exclude_mailchimp:
        clauses.append('COALESCE(source, "") <> "Mailchimp"')
    if exclude_closed:
        clauses.append('COALESCE(status, "") <> "Closed"')
    if exclude_inactive:
        clauses.append('COALESCE(is_active, 1) = 1')
    if exclude_duplicate:
        clauses.append('COALESCE(is_duplicate, 0) = 0')
    if only_customers:
        clauses.append('COALESCE(is_customer, 0) = 1')

    if clauses:
        sql += " WHERE " + " AND ".join(clauses)

    sql += ' ORDER BY "Customer Name" COLLATE NOCASE ASC'

    rows = cur.execute(sql, params).fetchall()
    data = rows_to_dicts(cur, rows)
    conn.close()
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
