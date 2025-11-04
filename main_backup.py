# main.py (v4 + dbinfo + JACK_DB env + FileResponse routes)
import os
import sqlite3
from datetime import datetime
from typing import Dict, List, Optional

from fastapi import FastAPI, Query, Request, HTTPException, Form
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from fastapi.templating import Jinja2Templates

APP_VERSION = "v4.2 (strict filters + dbinfo + version)"

# ========= Config =========
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
# Allow overriding DB via environment variable JACK_DB
DB_PATH = os.environ.get("JACK_DB") or os.path.join(BASE_DIR, "clients.db")

TEMPLATES_DIR = os.path.join(BASE_DIR, "templates")
STATIC_DIR = os.path.join(BASE_DIR, "static")

os.makedirs(TEMPLATES_DIR, exist_ok=True)
os.makedirs(STATIC_DIR, exist_ok=True)

# ========= App =========
app = FastAPI(title="Jack App - Clients (v4 + dbinfo)")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
templates = Jinja2Templates(directory=TEMPLATES_DIR)

# ---------- Notes schema helpers (rowid fallback + timestamp support) ----------
def notes_columns():
    try:
        conn = get_conn()
        cur = conn.cursor()
        cur.execute("PRAGMA table_info(notes)")
        cols = [row["name"].lower() for row in cur.fetchall()]
        conn.close()
        return set(cols)
    except Exception:
        return set()

def notes_select_sql():
    cols = notes_columns()
    sels = []
    # id (fallback to rowid)
    if "id" in cols: sels.append("id AS id")
    else: sels.append("rowid AS id")
    # required fields
    if "client_id" in cols: sels.append("client_id AS client_id")
    else: sels.append("NULL AS client_id")
    if "content" in cols: sels.append("content AS content")
    else: sels.append("NULL AS content")
    # created_at surrogate
    if "created_at" in cols: sels.append("created_at AS created_at")
    elif "timestamp" in cols: sels.append("timestamp AS created_at")
    else: sels.append("'' AS created_at")
    # optional updated_at
    if "updated_at" in cols: sels.append("updated_at AS updated_at")
    else: sels.append("'' AS updated_at")
    return "SELECT " + ", ".join(sels) + " FROM notes"

def notes_insert(cur, client_id, content, now):
    cols = notes_columns()
    if not cols:
        raise Exception("table 'notes' not found")
    fields = []; placeholders = []; params = {}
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

def notes_update(cur, note_id, content, now):
    cols = notes_columns()
    sets = []; params = {"id": note_id}
    if "content" in cols:
        sets.append("content = :content"); params["content"] = content
    if "updated_at" in cols:
        sets.append("updated_at = :updated_at"); params["updated_at"] = now
    if not sets:
        raise Exception("no updatable columns in notes table")
    where = "id = :id" if "id" in cols else "rowid = :id"
    sql = f"UPDATE notes SET {', '.join(sets)} WHERE {where}"
    cur.execute(sql, params)



# ========= Helpers =========
def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def norm(s: str) -> str:
    return "".join(ch for ch in s.lower() if ch.isalnum())

def get_clients_columns() -> List[str]:
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("PRAGMA table_info(clients)")
    cols = [row[1] for row in cur.fetchall()]  # 1 = name
    conn.close()
    return cols

def build_name_map(cols: List[str]) -> Dict[str, str]:
    mp = {}
    for c in cols:
        mp[norm(c)] = c
    return mp

SYNONYMS = {
    "contact_name": ["Name of Contact","Contact Name","Contact","Contato","Nome do Contato"],
    "customer_name": ["Customer Name","CustomerName","customer_name","Name","Customer"],
    "city": ["City","cidade"],
    "state": ["State","UF","state_code"],
    "email": ["Email","email_address","E-mail"],
    "phone": ["Phone","Telefone","phone_number"],
    "salesman": ["Salesman","Rep","Representative","Seller"],
    "timezone": ["Time Zone","TimeZone","timezone","Time zone"],
    "yearly_volume": ["Yearly Volume","YearlyVolume","Annual Volume","annual_volume"],
    "last_call": ["Last Call","LastCall","last_contact","Last Contact"],
    "next_call": ["Next Call","NextCall","next_contact","Next Contact"],
    "obs": ["obs","Obs","Observations","observacoes","Notes","notes","comments","comment"],
    "ccode": ["C. Code","C Code","C_Code","CCode","Code","Customer Code","CustomerCode","code"],
    "months": ["months","Months","Avg Months","avg_months"],
    "id": ["id","ID","Id"]
}

def resolve_columns() -> Dict[str, Optional[str]]:
    cols = get_clients_columns()
    mp = build_name_map(cols)
    resolved = {}
    for key, cands in SYNONYMS.items():
        found = None
        for cand in cands:
            if norm(cand) in mp:
                found = mp[norm(cand)]
                break
        resolved[key] = found
    return resolved

COL = resolve_columns()

def qid(col: Optional[str]) -> str:
    return f'"{col}"' if col else ""

def ensure_tables():
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS notes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            client_id INTEGER NOT NULL,
            content TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT (datetime('now')),
            updated_at TEXT
        )
        """
    )
    conn.commit()
    conn.close()

ensure_tables()


# ========= Routes (serve templates via FileResponse) =========
@app.get("/", response_class=HTMLResponse)
def root():
    return FileResponse(os.path.join(TEMPLATES_DIR, "index.html"))

@app.get("/index", response_class=HTMLResponse)
def index(request: Request):
    return FileResponse(os.path.join(TEMPLATES_DIR, "index.html"))

@app.get("/client/{client_id}", response_class=HTMLResponse)
def client_page(request: Request, client_id: int):
    return FileResponse(os.path.join(TEMPLATES_DIR, "client.html"))


# ========= Debug helpers =========
@app.get("/debug/paths")
def debug_paths():
    try:
        size = os.path.getsize(DB_PATH)
        mtime = os.path.getmtime(DB_PATH)
    except Exception:
        size = None
        mtime = None
    return {
        "BASE_DIR": BASE_DIR,
        "TEMPLATES_DIR": TEMPLATES_DIR,
        "STATIC_DIR": STATIC_DIR,
        "DB_PATH": DB_PATH,
        "DB_size_bytes": size,
        "DB_mtime": mtime,
        "exists": {
            "templates_dir": os.path.isdir(TEMPLATES_DIR),
            "static_dir": os.path.isdir(STATIC_DIR),
            "index_html": os.path.isfile(os.path.join(TEMPLATES_DIR, "index.html")),
            "client_html": os.path.isfile(os.path.join(TEMPLATES_DIR, "client.html")),
            "style_css": os.path.isfile(os.path.join(STATIC_DIR, "style.css")),
            "db_file": os.path.isfile(DB_PATH) if DB_PATH else False,
        }
    }

@app.get("/debug/dbinfo")
def dbinfo():
    import os, time
    path = DB_PATH
    try:
        size = os.path.getsize(path)
        modified = time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(os.path.getmtime(path)))
    except Exception:
        size = None
        modified = None
    try:
        conn = get_conn()
        cur = conn.cursor()
        cur.execute("SELECT COUNT(*) FROM clients")
        total = cur.fetchone()[0]
        # show a sample of column names
        cur.execute("PRAGMA table_info(clients)")
        cols = [r[1] for r in cur.fetchall()]
        conn.close()
    except Exception as e:
        total = None
        cols = []
    return {"path": path, "size_bytes": size, "modified": modified, "rows": total, "columns": cols}

@app.get("/index_raw", response_class=HTMLResponse)
def index_raw():
    html = """
    <!DOCTYPE html><html><head><meta charset='utf-8'><title>Jack App — Raw</title></head>
    <body style="font-family:system-ui; padding:20px">
      <h1>Jack App — index_raw</h1>
      <p>Se você está vendo isto, o servidor está ok. Use <a href='/'>/</a> ou <a href='/index'>/index</a>.</p>
    </body></html>
    """
    return HTMLResponse(html)


# ========= Normalização de saída =========
def value_from(d: Dict, keys: List[str]):
    for k in keys:
        if k and k in d and d[k] not in (None, ""):
            return d[k]
    return d.get(keys[0], None)

def normalize_row(d: Dict) -> Dict:
    out = dict(d)
    out["Customer Name"] = value_from(d, [COL.get("customer_name")])
    out["City"] = value_from(d, [COL.get("city")])
    out["State"] = value_from(d, [COL.get("state")])
    out["Email"] = value_from(d, [COL.get("email")])
    out["Phone"] = value_from(d, [COL.get("phone")])
    out["Salesman"] = value_from(d, [COL.get("salesman")])
    out["Name of Contact"] = value_from(d, [COL.get("contact_name")])
    out["Time Zone"] = value_from(d, [COL.get("timezone")])
    out["Yearly Volume"] = value_from(d, [COL.get("yearly_volume")])
    out["Last Call"] = value_from(d, [COL.get("last_call")])
    out["Next Call"] = value_from(d, [COL.get("next_call")])
    out["obs"] = value_from(d, [COL.get("obs")])
    out["C. Code"] = value_from(d, [COL.get("ccode")])
    out["months"] = value_from(d, [COL.get("months")])
    if "id" not in out and COL.get("id"):
        out["id"] = d.get(COL.get("id"))
    return out


# ========= API: Clients (v4 filters) =========
@app.get("/api/clients")
def get_clients(
    search: str = Query("", description="Busca por nome/empresa/cidade"),
    state: str = Query("", description="Sigla do estado"),
    exclude_mailchimp: bool = Query(False, description="Ocultar clientes com 'Mailchimp'"),
    exclude_closed: bool = Query(False, description="Ocultar clientes com 'Closed'"),
    exclude_inactive: bool = Query(False, description="Ocultar clientes 'Inactive'"),
    exclude_duplicate: bool = Query(False, description="Ocultar clientes 'Duplicate'"),
    exclude_keywords: str = Query("", description="Palavras separadas por vírgula a ocultar"),
    debug: bool = Query(False, description="Retorna metadados de debug sobre os filtros aplicados"),
):
    conn = get_conn()
    cur = conn.cursor()

    conditions = []
    params = {}

    name_col = COL.get("customer_name")
    city_col = COL.get("city")
    state_col = COL.get("state")
    obs_col = COL.get("obs")
    last_call_col = COL.get("last_call")
    next_call_col = COL.get("next_call")
    email_col = COL.get("email")
    salesman_col = COL.get("salesman")

    # Busca por nome/cidade
    if search.strip() and (name_col or city_col):
        params["search"] = f"%{search.lower().strip()}%"
        sub = []
        if name_col:
            sub.append(f"LOWER(COALESCE({qid(name_col)}, '')) LIKE :search")
        if city_col:
            sub.append(f"LOWER(COALESCE({qid(city_col)}, '')) LIKE :search")
        if sub:
            conditions.append("(" + " OR ".join(sub) + ")")

    # Filtro por estado
    if state.strip() and state_col:
        params["state"] = state.lower().strip()
        conditions.append(f"LOWER(COALESCE({qid(state_col)}, '')) = :state")

    # Colunas onde procuramos palavras-chave
    scan_cols = [name_col, obs_col, next_call_col, last_call_col, email_col, salesman_col]
    scan_cols = [c for c in scan_cols if c]

    def norm_sql(col):
        base = f"LOWER(COALESCE({qid(col)}, ''))"
        base = f"REPLACE(REPLACE(REPLACE({base}, ' ', ''), '-', ''), '_', '')"
        return base

    # ---------- Exclusions (STRICT GUARD) ----------
    tokens = []
    # Only add tokens if at least one exclusion flag OR keywords is provided
    flags_on = any([exclude_mailchimp, exclude_closed, exclude_inactive, exclude_duplicate]) or bool(exclude_keywords.strip())
    if flags_on:
        if exclude_mailchimp: tokens.append("mailchimp")
        if exclude_closed: tokens.append("closed")
        if exclude_inactive: tokens.append("inactive")
        if exclude_duplicate: tokens.append("duplicate")
        if exclude_keywords.strip():
            for raw in exclude_keywords.split(","):
                t = "".join(ch for ch in raw.strip().lower() if ch.isalnum())
                if t:
                    tokens.append(t)

    seen = set()
    uniq_tokens = []
    for t in tokens:
        if t not in seen:
            uniq_tokens.append(t); seen.add(t)

    applied_filters = []
    kw_i = 0
    for token in uniq_tokens:
        sub = []
        pname = f"kw_{kw_i}"
        params[pname] = f"%{token}%"
        for col in scan_cols:
            sub.append(f"{norm_sql(col)} LIKE :{pname}")
        if sub:
            conditions.append("NOT (" + " OR ".join(sub) + ")")
            applied_filters.append({"token": token, "cols": scan_cols})
        kw_i += 1

    sql = "SELECT * FROM clients"
    if conditions:
        sql += " WHERE " + " AND ".join(conditions)

    if name_col:
        sql += f" ORDER BY LOWER(COALESCE({qid(name_col)}, ''))"
    else:
        sql += " ORDER BY 1"

    cur.execute(sql, params)
    rows = [normalize_row(dict(r)) for r in cur.fetchall()]
    conn.close()

    if debug:
        return {
            "count": len(rows),
            "items": rows[:10],  # preview
            "debug": {
                "applied_filters": applied_filters,
                "params": params,
                "conditions": conditions,
                "tokens": uniq_tokens,
                "scan_cols": scan_cols,
            }
        }
    return {"count": len(rows), "items": rows}


@app.get("/debug/version")
def debug_version():
    import platform, os, time
    return {
        "version": APP_VERSION,
        "python": platform.python_version(),
        "db_path": DB_PATH,
        "columns": COL,
        "time": time.strftime("%Y-%m-%d %H:%M:%S"),
    }


@app.get("/api/client/{client_id}")
def get_client(client_id: int):
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT * FROM clients WHERE id = :id", {"id": client_id})
    row = cur.fetchone()
    if not row:
        ccode_col = COL.get("ccode")
        if ccode_col:
            cur.execute(f"SELECT * FROM clients WHERE {qid(ccode_col)} = :id", {"id": client_id})
            row = cur.fetchone()
    conn.close()
    if not row:
        raise HTTPException(status_code=404, detail="Cliente não encontrado")
    return normalize_row(dict(row))


# ========= API: Notes =========
@app.get("/api/notes")
def list_notes(client_id: int = Query(...)):
    conn = get_conn()
    cur = conn.cursor()
    # Order by id/rowid surrogate only (never by created_at to avoid schema issues)
    sql = notes_select_sql() + " WHERE (client_id = :cid OR :cid IS NULL) ORDER BY id DESC"
    cur.execute(sql, {"cid": client_id})
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return {"count": len(rows), "items": rows}


@app.get("/debug/version")
def debug_version():
    import platform, os, time
    return {
        "version": APP_VERSION,
        "python": platform.python_version(),
        "db_path": DB_PATH,
        "columns": COL,
        "time": time.strftime("%Y-%m-%d %H:%M:%S"),
    }


@app.post("/api/notes")
def add_note(client_id: int = Form(None), content: str = Form(...)):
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
        raise HTTPException(status_code=400, detail="Conteúdo da nota não pode ser vazio.")
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT id FROM notes WHERE id = :id", {"id": note_id})
    if not cur.fetchone():
        conn.close();
        raise HTTPException(status_code=404, detail="Nota não encontrada.")

    now = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
    cur.execute(
        "UPDATE notes SET content = :content, updated_at = :updated_at WHERE id = :id",
        {"content": content.strip(), "updated_at": now, "id": note_id},
    )
    conn.commit()
    conn.close()
    return {"id": note_id, "content": content.strip(), "updated_at": now}


# ========= Saúde do app =========
@app.get("/healthz")
def healthcheck():
    try:
        conn = get_conn()
        cur = conn.cursor()
        cur.execute("SELECT 1")
        conn.close()
        return {"status": "ok", "columns": COL, "db": DB_PATH}
    except Exception as e:
        return JSONResponse(status_code=500, content={"status": "error", "detail": str(e)})


# ========= Exec local =========
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8000)

@app.get("/debug/notes_schema")
def debug_notes_schema():
    cols = list(notes_columns())
    return {"notes_columns": cols}