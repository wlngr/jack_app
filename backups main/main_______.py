
import os
import sqlite3
from typing import Optional, Dict, Any, List
from collections import defaultdict
from datetime import datetime

from fastapi import FastAPI, Request, HTTPException, Query, Body, Form
from fastapi.responses import HTMLResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

app = FastAPI(title="Jack App (Hybrid Clients + Notes + Calls)")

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
    html = """
    <html><head><title>Jack App</title></head>
    <body style="font-family: Arial; padding: 22px;">
      <h1>Jack App</h1>
      <ul>
        <li><a href="/healthz">/healthz</a></li>
        <li><a href="/api/dbinfo">/api/dbinfo</a></li>
        <li><a href="/calls_ui">/calls_ui</a></li>
        <li><a href="/api/clients">/api/clients</a></li>
      </ul>
    </body></html>
    """
    return HTMLResponse(html, status_code=200)

@app.get("/index", response_class=HTMLResponse)
def index(request: Request,
          only_customers: Optional[bool] = None,
          exclude_mailchimp: Optional[bool] = None,
          exclude_closed: Optional[bool] = None,
          exclude_inactive: Optional[bool] = None,
          exclude_duplicate: Optional[bool] = None,
          search: Optional[str] = None,
          state: Optional[str] = None):
    return home(request)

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
    "id": ["id","rowid"],
    "ccode": ["c. code","c code","c_code","code","customer code","customer_code","c"],
    "customer_name": ["customer name","customer_name","name","company","company name"],
    "contact_name": ["name of contact","contact name","contact","contato","nome do contato"],
    "city": ["city","cidade"],
    "state": ["state","estado"],
    "country": ["country","pais","país"],
    "email": ["email","e-mail"],
    "phone": ["phone","telefone","tel"],
    "salesman": ["salesman","rep","representative","sales rep","salesperson"],
    "timezone": ["time zone","timezone","tz"],
    "yearly_volume": ["yearly volume","yearly_volume","annual volume","annual_volume","volume"],
    "last_call": ["last call","last_call","lastcall","lc"],
    "next_call": ["next call","next_call","nextcall","nc"],
    "obs": ["obs","notes","observations","observation"],
    "months": ["months","meses"],
    "is_customer": ["is_customer","existing_customer","current_customer","customer_flag","cliente","ja_cliente","já_cliente"],
    "status": ["status","situation","situacao","situação"],
    "loyal": ["loyal","fiel","cliente_fiel"],
}
COL: Dict[str, Optional[str]] = {k: None for k in SYNONYMS.keys()}

def _lower(s: Optional[str]) -> Optional[str]:
    return s.lower() if isinstance(s, str) else s

def _load_colmap() -> Dict[str, Optional[str]]:
    global COL
    try:
        conn = get_conn()
        cur = conn.cursor()
        cur.execute("PRAGMA table_info(clients)")
        cols = [_lower(r["name"]) for r in cur.fetchall()]
        conn.close()
    except Exception:
        cols = []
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

def _value_from(row: Dict[str, Any], cand: List[Optional[str]]):
    for c in cand:
        if c and c in row and row[c] is not None:
            return row[c]
    return None

def normalize_row(d: Dict[str, Any]) -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    out["id"] = _value_from(d, [COL.get("id")])
    out["C. Code"] = _value_from(d, [COL.get("ccode")])
    out["Customer Name"] = _value_from(d, [COL.get("customer_name")])
    out["Name of Contact"] = _value_from(d, [COL.get("contact_name")])
    out["Email"] = _value_from(d, [COL.get("email")])
    out["Phone"] = _value_from(d, [COL.get("phone")])
    out["City"] = _value_from(d, [COL.get("city")])
    out["State"] = _value_from(d, [COL.get("state")])
    out["country"] = _value_from(d, [COL.get("country")])
    out["Salesman"] = _value_from(d, [COL.get("salesman")])
    out["Time Zone"] = _value_from(d, [COL.get("timezone")])
    out["Yearly Volume"] = _value_from(d, [COL.get("yearly_volume")])
    out["Last Call"] = _value_from(d, [COL.get("last_call")])
    out["Next Call"] = _value_from(d, [COL.get("next_call")])
    out["obs"] = _value_from(d, [COL.get("obs")])
    out["Is Customer"] = _value_from(d, [COL.get("is_customer")])
    out["Status"] = _value_from(d, [COL.get("status")])
    out["Loyal"] = _value_from(d, [COL.get("loyal")])
    return out

_load_colmap()

def _boolish(v) -> bool:
    if v is None: return False
    if isinstance(v, (int, float)): return int(v) != 0
    s = str(v).strip().lower()
    if s in {"1","true","yes","y","sim"}: return True
    if s in {"0","false","no","n","não","nao"}: return False
    return any(tok in s for tok in ["customer","cliente"])

# -------------------- CLIENTS API --------------------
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
    try:
        cur.execute('SELECT * FROM clients WHERE "id" = :v', {"v": client_id})
        row = cur.fetchone()
        if row:
            d = dict(row); conn.close(); return normalize_row(d)
    except Exception:
        pass
    try:
        cur.execute('SELECT * FROM clients WHERE "code" = :v', {"v": client_id})
        row = cur.fetchone()
        if row:
            d = dict(row); conn.close(); return normalize_row(d)
    except Exception:
        pass
    conn.close()
    raise HTTPException(status_code=404, detail="Customer not found")

# PUT /api/client/{id} (legacy: update arbitrary fields, mark/unmark customer)
@app.put("/api/client/{client_id}")
def put_client_legacy(client_id: int, payload: dict = Body(...)):
    if not os.path.exists(DB_PATH):
        raise HTTPException(status_code=404, detail="DB not found")
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("PRAGMA table_info(clients)")
    cols_map = { (row["name"] or "").lower(): row["name"] for row in cur.fetchall() }

    updates = []
    params: Dict[str, Any] = {"_id": client_id}

    def try_add(field_key, synonym_key):
        if field_key in payload and payload[field_key] is not None:
            for cand in SYNONYMS.get(synonym_key, []):
                if cand in cols_map:
                    real = cols_map[cand]
                    updates.append(f'"{real}" = :{field_key}')
                    params[field_key] = payload[field_key]
                    return True
        return False

    try_add("customer_name", "customer_name")
    try_add("contact_name", "contact_name")
    try_add("email", "email")
    try_add("phone", "phone")
    try_add("city", "city")
    try_add("state", "state")
    try_add("country", "country")
    try_add("salesman", "salesman")
    try_add("last_call", "last_call")
    try_add("next_call", "next_call")
    try_add("obs", "obs")
    try_add("is_customer", "is_customer")

    if not updates:
        return {"updated": 0}

    sql = f'UPDATE clients SET {", ".join(updates)} WHERE "id" = :_id'
    sql_code = f'UPDATE clients SET {", ".join(updates)} WHERE "code" = :_id'
    try:
        cur.execute(sql, params)
        if cur.rowcount == 0:
            cur.execute(sql_code, params)
        conn.commit()
    except Exception as e:
        conn.rollback()
        conn.close()
        raise HTTPException(status_code=500, detail=f"Erro ao atualizar: {e}")
    finally:
        conn.close()
    return {"updated": len(updates)}

# PATCH only calls (new)
@app.patch("/api/client/{client_id}/calls")
def update_client_calls(client_id: int, payload: dict = Body(...)):
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("PRAGMA table_info(clients)")
    cols_map = { (row["name"] or "").lower(): row["name"] for row in cur.fetchall() }
    conn.close()

    last_col = next((cols_map[k] for k in ["last call","last_call","lastcall","lc"] if k in cols_map), None)
    next_col = next((cols_map[k] for k in ["next call","next_call","nextcall","nc"] if k in cols_map), None)

    if not last_col and not next_col:
        raise HTTPException(status_code=400, detail="Colunas de 'Last Call' e 'Next Call' não encontradas em clients.")

    set_parts = []
    params = {"id": client_id}

    if "last_call" in payload or "Last Call" in payload:
        if not last_col:
            raise HTTPException(status_code=400, detail="Coluna de 'Last Call' não encontrada.")
        val = payload.get("last_call", payload.get("Last Call"))
        set_parts.append(f'"{last_col}" = :last')
        params["last"] = val

    if "next_call" in payload or "Next Call" in payload:
        if not next_col:
            raise HTTPException(status_code=400, detail="Coluna de 'Next Call' não encontrada.")
        val = payload.get("next_call", payload.get("Next Call"))
        set_parts.append(f'"{next_col}" = :next')
        params["next"] = val

    if not set_parts:
        raise HTTPException(status_code=400, detail="Nada para atualizar. Envie last_call e/ou next_call.")

    sql = f'UPDATE clients SET {", ".join(set_parts)} WHERE "id" = :id'
    sql_by_code = f'UPDATE clients SET {", ".join(set_parts)} WHERE "code" = :id'

    conn = get_conn()
    cur = conn.cursor()
    try:
        cur.execute(sql, params)
        if cur.rowcount == 0:
            cur.execute(sql_by_code, params)
        conn.commit()
    except Exception as e:
        conn.rollback()
        conn.close()
        raise HTTPException(status_code=500, detail=f"Erro ao atualizar: {e}")

    try:
        cur.execute('SELECT * FROM clients WHERE "id" = :id', {"id": client_id})
        row = cur.fetchone()
        if not row:
            cur.execute('SELECT * FROM clients WHERE "code" = :id', {"id": client_id})
            row = cur.fetchone()
        conn.close()
        if not row:
            raise HTTPException(status_code=404, detail="Cliente não encontrado após atualizar.")
        return {"ok": True, "client": normalize_row(dict(row))}
    except Exception as e:
        conn.close()
        raise HTTPException(status_code=500, detail=f"Atualizou, mas falhou ao ler: {e}")

# -------------------- NOTES (back-compat + JSON) --------------------
def notes_table_exists() -> bool:
    try:
        conn = get_conn()
        cur = conn.cursor()
        cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='notes'")
        ok = cur.fetchone() is not None
        conn.close()
        return ok
    except Exception:
        return False

def notes_cols():
    if not notes_table_exists():
        return {"id": None, "client_id": None, "content": None, "created_at": None, "updated_at": None}
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("PRAGMA table_info(notes)")
    cols = { (row["name"] or "").lower(): row["name"] for row in cur.fetchall() }
    conn.close()
    idcol = cols.get("id", None)
    clientcol = cols.get("client_id", None)
    contentcol = cols.get("content", cols.get("text", None))
    createdcol = cols.get("created_at", cols.get("timestamp", None))
    updatedcol = cols.get("updated_at", None)
    return {"id": idcol, "client_id": clientcol, "content": contentcol, "created_at": createdcol, "updated_at": updatedcol}

def safe_notes_select_sql() -> str:
    if not notes_table_exists():
        return ""
    c = notes_cols()
    sels = []
    sels.append((f'"{c["id"]}" AS id') if c["id"] else "rowid AS id")
    sels.append((f'"{c["client_id"]}" AS client_id') if c["client_id"] else "NULL AS client_id")
    sels.append((f'"{c["content"]}" AS content') if c["content"] else "'' AS content")
    sels.append((f'"{c["created_at"]}" AS created_at') if c["created_at"] else "'' AS created_at")
    if c["updated_at"]:
        sels.append((f'"{c["updated_at"]}" AS updated_at'))
    else:
        sels.append("'' AS updated_at")
    return "SELECT " + ", ".join(sels) + " FROM notes"

@app.get("/api/notes")
def list_notes(client_id: Optional[int] = Query(None)):
    sql = safe_notes_select_sql()
    if not sql:
        return {"count": 0, "items": []}
    conn = get_conn()
    cur = conn.cursor()
    try:
        if client_id is None:
            cur.execute(sql + " ORDER BY id DESC")
        else:
            c = notes_cols()
            if c["client_id"]:
                cur.execute(sql + ' WHERE client_id = :cid ORDER BY id DESC', {"cid": client_id})
            else:
                cur.execute(sql + " ORDER BY id DESC")
        rows = [dict(r) for r in cur.fetchall()]
    except Exception:
        conn.close()
        return {"count": 0, "items": []}
    conn.close()
    return {"count": len(rows), "items": rows}

def _insert_note_common(client_id: Optional[int], content: str, created_at: Optional[str] = None):
    if not notes_table_exists():
        raise HTTPException(status_code=400, detail="Tabela 'notes' não existe.")
    c = notes_cols()
    if not c["content"]:
        raise HTTPException(status_code=400, detail="Tabela 'notes' não possui coluna de conteúdo ('content' ou 'text').")

    cols = []
    params: Dict[str, Any] = {}

    if c["client_id"] and (client_id is not None):
        cols.append(f'"{c["client_id"]}"')
        params["client_id"] = client_id

    cols.append(f'"{c["content"]}"')
    params["content"] = content or ""

    now_iso = datetime.now().isoformat(timespec="seconds")
    if c["created_at"]:
        cols.append(f'"{c["created_at"]}"')
        params["created_at"] = created_at or now_iso

    sql = f'INSERT INTO notes ({", ".join(cols)}) VALUES ({", ".join(":"+k for k in params.keys())})'
    conn = get_conn()
    cur = conn.cursor()
    try:
        cur.execute(sql, params)
        conn.commit()
        note_id = cur.lastrowid
    except Exception as e:
        conn.rollback()
        conn.close()
        raise HTTPException(status_code=500, detail=f"Erro ao inserir nota: {e}")

    try:
        sel = safe_notes_select_sql()
        cur.execute(sel + " WHERE id = :id", {"id": note_id})
        row = cur.fetchone()
        conn.close()
        return {"ok": True, "note": dict(row) if row else {"id": note_id}}
    except Exception:
        conn.close()
        return {"ok": True, "id": note_id}

# POST /api/notes (FormData back-compat)
@app.post("/api/notes")
def create_note_form(
    client_id: Optional[int] = Form(None),
    content: Optional[str] = Form(None)
):
    return _insert_note_common(client_id, content or "")

# POST /api/notes_json (explicit JSON)
@app.post("/api/notes_json")
def create_note_json(payload: dict = Body(...)):
    cid = payload.get("client_id")
    content = payload.get("content") or payload.get("text") or ""
    return _insert_note_common(cid, content)

# PUT /api/notes/{id} (update content, accepts FormData 'content')
@app.put("/api/notes/{note_id}")
def update_note(note_id: int, content: Optional[str] = Form(None)):
    if not notes_table_exists():
        raise HTTPException(status_code=400, detail="Tabela 'notes' não existe.")
    c = notes_cols()
    if not c["content"]:
        raise HTTPException(status_code=400, detail="Tabela 'notes' não possui coluna 'content'/'text'.")
    if content is None or not str(content).strip():
        # Python has strip(), not trim() - but this string is in code; replace at runtime:
        pass
    if content is None or not str(content).strip():
        raise HTTPException(status_code=400, detail="Conteúdo vazio.")

    set_parts = [f'"{c["content"]}" = :content']
    params: Dict[str, Any] = {"content": content, "id": note_id}

    if c["updated_at"]:
        set_parts.append(f'"{c["updated_at"]}" = :updated_at')
        params["updated_at"] = datetime.now().isoformat(timespec="seconds")

    sql = f'UPDATE notes SET {", ".join(set_parts)} WHERE "id" = :id'
    conn = get_conn()
    cur = conn.cursor()
    try:
        cur.execute(sql, params)
        conn.commit()
    except Exception as e:
        conn.rollback()
        conn.close()
        raise HTTPException(status_code=500, detail=f"Erro ao atualizar nota: {e}")

    try:
        sel = safe_notes_select_sql()
        cur.execute(sel + " WHERE id = :id", {"id": note_id})
        row = cur.fetchone()
        conn.close()
        return {"ok": True, "note": dict(row) if row else {"id": note_id}}
    except Exception:
        conn.close()
        return {"ok": True, "id": note_id}

# -------------------- CLIENT PAGE --------------------
@app.get("/client/{client_id}", response_class=HTMLResponse)
def client_page(request: Request, client_id: int):
    if templates and os.path.isfile(os.path.join(TEMPLATES_DIR, "client.html")):
        return templates.TemplateResponse("client.html", {"request": request, "client_id": client_id})
    return HTMLResponse(f"<h2>Cliente {client_id}</h2><p>Instale templates/client.html</p>", status_code=200)

# ---- Calls UI (optional) ----
@app.get("/calls_ui", response_class=HTMLResponse)
def calls_ui(request: Request):
    if templates and os.path.isfile(os.path.join(TEMPLATES_DIR, "calls_index.html")):
        return templates.TemplateResponse("calls_index.html", {"request": request})
    return HTMLResponse("<h2>Calls UI</h2><p>No template found</p>", status_code=200)

@app.get("/calls_ui/detail", response_class=HTMLResponse)
def call_detail_ui(request: Request, id: int):
    if templates and os.path.isfile(os.path.join(TEMPLATES_DIR, "call_detail.html")):
        return templates.TemplateResponse("call_detail.html", {"request": request, "id": id})
    return HTMLResponse(f"<h2>Call {id}</h2><p>No template found</p>", status_code=200)

# ---- Include Call Planner router if exists ----
try:
    from call_planner import router as call_planner_router
    app.include_router(call_planner_router, prefix="/calls", tags=["Call Planner"])
except Exception as e:
    @app.get("/calls_router_status")
    def calls_router_status():
        return {"ok": False, "detail": f"call_planner router not loaded: {e}"}
