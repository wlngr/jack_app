import os
import sqlite3
from typing import Optional, Dict, Any, List
from collections import defaultdict
from datetime import datetime

from fastapi import FastAPI, Request, HTTPException, Query, Form, Body
from fastapi.responses import HTMLResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

# =========================
# Paths & App bootstrap
# =========================
APP_DIR = os.path.dirname(os.path.abspath(__file__))
TEMPLATES_DIR = os.path.join(APP_DIR, "templates")
STATIC_DIR = os.path.join(APP_DIR, "static")

DB_PATH = (
    os.environ.get("JACKAPP_DB")
    or os.environ.get("JACK_DB")
    or os.path.join(APP_DIR, "clients.db")
)

app = FastAPI(title="Jack App (Filters + Call Planner stable)")

if os.path.isdir(STATIC_DIR):
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
templates = Jinja2Templates(directory=TEMPLATES_DIR) if os.path.isdir(TEMPLATES_DIR) else None

def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

# =========================
# Safe migration: notes.created_at
# =========================
try:
    conn_m = get_conn()
    cur_m = conn_m.cursor()
    cur_m.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='notes'")
    if cur_m.fetchone():
        cur_m.execute("PRAGMA table_info(notes)")
        cols = [r["name"].lower() for r in cur_m.fetchall()]
        if "created_at" not in cols:
            cur_m.execute("ALTER TABLE notes ADD COLUMN created_at TEXT")
            conn_m.commit()
            print("[DB MIGRATION] Column 'created_at' added to notes table.")
        else:
            print("[DB MIGRATION] Column 'created_at' already exists.")
    conn_m.close()
except Exception as e:
    print("[DB MIGRATION ERROR]", e)

# =========================
# UI routes
# =========================
@app.get("/", response_class=HTMLResponse)
def home(request: Request):
    if templates and os.path.isfile(os.path.join(TEMPLATES_DIR, "index.html")):
        return templates.TemplateResponse("index.html", {"request": request})
    return HTMLResponse("<h3>templates/index.html não encontrado</h3>", status_code=200)

@app.get("/client/{client_id}", response_class=HTMLResponse)
def client_page(request: Request, client_id: int):
    if templates and os.path.isfile(os.path.join(TEMPLATES_DIR, "client.html")):
        return templates.TemplateResponse("client.html", {"request": request, "client_id": client_id})
    return HTMLResponse(f"<h3>Client {client_id}</h3>", status_code=200)

@app.get("/callplanner", response_class=HTMLResponse)
def callplanner_page(request: Request):
    if templates and os.path.isfile(os.path.join(TEMPLATES_DIR, "callplanner.html")):
        return templates.TemplateResponse("callplanner.html", {"request": request})
    return HTMLResponse("<h3>templates/callplanner.html não encontrado</h3>", status_code=200)

@app.get("/favicon.ico")
def favicon():
    return Response(status_code=204)

@app.get("/healthz")
def healthz():
    return {"ok": True}

# =========================
# Column mapping & normalize
# =========================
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
    "is_customer": ["is_customer","existing_customer","current_customer","customer_flag","cliente","ja_cliente","já_cliente"],
    "status": ["status", "situation", "situacao", "situação"],
    "loyal": ["loyal", "fiel", "cliente_fiel"],
}
COL: Dict[str, Optional[str]] = {k: None for k in SYNONYMS.keys()}

def _lower(s: Optional[str]) -> Optional[str]:
    return s.lower() if isinstance(s, str) else s

def _load_colmap() -> Dict[str, Optional[str]]:
    global COL
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("PRAGMA table_info(clients)")
    cols = [_lower(r["name"]) for r in cur.fetchall()]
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

def _val(d: Dict[str, Any], cand: List[Optional[str]]):
    for c in cand:
        if c and c in d and d[c] is not None:
            return d[c]
    return None

def normalize_row(row_dict: Dict[str, Any]) -> Dict[str, Any]:
    d = {str(k).lower(): v for k, v in row_dict.items()}
    out: Dict[str, Any] = {}
    out["id"] = _val(d, [COL.get("id")])
    out["C. Code"] = _val(d, [COL.get("ccode")])
    out["Customer Name"] = _val(d, [COL.get("customer_name")])
    out["Name of Contact"] = _val(d, [COL.get("contact_name")])
    out["Email"] = _val(d, [COL.get("email")])
    out["Phone"] = _val(d, [COL.get("phone")])
    out["City"] = _val(d, [COL.get("city")])
    out["State"] = _val(d, [COL.get("state")])
    out["country"] = _val(d, [COL.get("country")])
    out["Salesman"] = _val(d, [COL.get("salesman")])
    out["Time Zone"] = _val(d, [COL.get("timezone")])
    out["Yearly Volume"] = _val(d, [COL.get("yearly_volume")])
    out["Last Call"] = _val(d, [COL.get("last_call")])
    out["Next Call"] = _val(d, [COL.get("next_call")])
    out["obs"] = _val(d, [COL.get("obs")])
    out["Is Customer"] = _val(d, [COL.get("is_customer")])
    out["Status"] = _val(d, [COL.get("status")])
    out["Loyal"] = _val(d, [COL.get("loyal")])
    return out

_load_colmap()

def _boolish(v) -> bool:
    if v is None: return False
    if isinstance(v, (int, float)): return int(v) != 0
    s = str(v).strip().lower()
    if s in {"1","true","yes","y","sim"}: return True
    if s in {"0","false","no","n","não","nao"}: return False
    return any(tok in s for tok in ["customer","cliente"])

def _norm_token(s: Optional[str]) -> str:
    return (str(s or "")).lower().replace(" ", "").replace("-", "").replace("_", "")

def _has_token(v: Optional[str], token: str) -> bool:
    if v is None: return False
    return token in _norm_token(v)

# =========================
# /api/clients (filtros preservados)
# =========================
@app.get("/api/clients")
def api_clients(
    search: Optional[str] = Query(None, alias="q"),   # aceita ?q= e ?search=
    state: Optional[str] = None,
    only_customers: bool = False,
    exclude_mailchimp: bool = False,
    exclude_closed: bool = False,
    exclude_inactive: bool = False,
    exclude_duplicate: bool = False,
    exclude_keywords: Optional[str] = None,
    search_alt: Optional[str] = Query(None, alias="search"),
):
    # harmoniza q/search
    if not search and search_alt:
        search = search_alt

    if not os.path.exists(DB_PATH):
        return {"count": 0, "items": [], "visible": 0, "visible_customers": 0}

    conn = get_conn()
    cur = conn.cursor()
    try:
        cur.execute("SELECT * FROM clients")
        rows = [dict(r) for r in cur.fetchall()]
        # index notes (para excluir por palavras, etc.)
        notes_map = defaultdict(str)
        try:
            cur.execute("SELECT client_id, content FROM notes")
            for cid, content in cur.fetchall():
                if cid is not None and content:
                    notes_map[int(cid)] += " " + str(content).lower()
        except Exception:
            pass
    finally:
        conn.close()

    items: List[Dict[str, Any]] = []
    for r in rows:
        nr = normalize_row(r)
        cid = nr.get("id")

        # busca simples (nome, contato, cidade, email, fone, vendedor, status)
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

        # exclusão por palavras-chave arbitrárias
        if exclude_keywords:
            toks = [t.strip().lower() for t in exclude_keywords.split(",") if t.strip()]
            hay = " ".join([str(v or "") for v in nr.values()]).lower()
            if any(t in hay for t in toks):
                continue

        # helper para bater tokens (em campos + notes)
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
            if any(_has_token(f, token) for f in fields if f):
                return True
            return False

        # filtros clássicos (como no backup funcional)
        if exclude_mailchimp and token_hit("mailchimp"):
            continue
        if exclude_closed and token_hit("closed"):
            continue
        if exclude_inactive and token_hit("inactive"):
            continue
        if exclude_duplicate and token_hit("duplicate"):
            continue

        if only_customers:
            if not (_boolish(nr.get("Is Customer")) or nr.get("C. Code")):
                continue

        items.append(nr)

    # filtro por estado
    if state:
        items = [x for x in items if (str(x.get("State") or "").upper() == state.upper())]

    total_visible = len(items)
    visible_customers = sum(1 for x in items if (_boolish(x.get("Is Customer")) or x.get("C. Code")))

    return {"count": total_visible, "items": items, "visible": total_visible, "visible_customers": visible_customers}

# =========================
# /api/client/{id} (id ou code)
# =========================
@app.get("/api/client/{client_id}")
def get_client(client_id: int):
    conn = sqlite3.connect("clients.db")
    cur = conn.cursor()
    cur.execute("SELECT * FROM clients WHERE id = ?", (client_id,))
    row = cur.fetchone()
    if not row:
        conn.close()
        return {"error": "Client not found"}

    columns = [desc[0].lower() for desc in cur.description]
    client = dict(zip(columns, row))
    conn.close()

    # 🔁 Compatibilidade com o front-end
    response = {}
    response["id"] = client.get("id")
    response["Customer Name"] = client.get("customer_name") or ""
    response["Name of Contact"] = client.get("contact_name") or ""
    response["Phone"] = client.get("phone") or ""
    response["Email"] = client.get("email") or ""
    response["City"] = client.get("city") or ""
    response["State"] = client.get("state") or ""
    response["Salesman"] = client.get("salesman") or ""
    response["Last Call"] = client.get("last_call") or ""
    response["Next Call"] = client.get("next_call") or ""
    response["Yearly Volume"] = client.get("yearly_volume") or ""
    response["country"] = client.get("country") or ""
    response["obs"] = client.get("obs") or ""
    response["Notes"] = client.get("obs") or ""  # 🟢 garante que apareça no front

    return response

@app.put("/api/client/{client_id}")
def update_client(client_id: int, data: dict):
    print(f"[UPDATE DEBUG] client_id={client_id}, data={data}")  # mostra no terminal o que vem do front

    conn = sqlite3.connect("clients.db")
    cur = conn.cursor()

    # === Garante que as colunas essenciais existam ===
    try:
        cur.execute("PRAGMA table_info(clients)")
        cols = [r[1].lower() for r in cur.fetchall()]
        to_add = []
        for col in ["contact_name", "yearly_volume", "obs"]:
            if col not in cols:
                to_add.append(col)
        for col in to_add:
            cur.execute(f"ALTER TABLE clients ADD COLUMN {col} TEXT")
            print(f"[DB MIGRATION] Added column {col}")
        conn.commit()
    except Exception as e:
        print(f"[DB MIGRATION] Erro ao verificar/adicionar colunas: {e}")

    # Atualiza lista de colunas existentes
    cur.execute("PRAGMA table_info(clients)")
    existing_cols = [r[1].lower() for r in cur.fetchall()]
    print(f"[DB] Existing columns: {existing_cols}")

    # === Mapeamento entre o front e o banco ===
    mapping = {
        "C. Code": "code",
        "Customer Name": "customer_name",
        "Name of Contact": "contact_name",
        "Contact": "contact_name",
        "Phone": "phone",
        "Email": "email",
        "City": "city",
        "State": "state",
        "Salesman": "salesman",
        "Last Call": "last_call",
        "Next Call": "next_call",
        "Is Customer": "is_customer",
        "Yearly Volume": "yearly_volume",
        "YearlyVolume": "yearly_volume",
        "Notes": "obs",
        "obs": "obs",
        "country": "country",
    }

    updated_cols = []
    skipped_cols = []

    for front_key, db_col in mapping.items():
        if front_key in data and data[front_key] is not None:
            if db_col.lower() in existing_cols:
                try:
                    cur.execute(
                        f"UPDATE clients SET {db_col} = ? WHERE id = ?",
                        (data[front_key], client_id),
                    )
                    updated_cols.append(db_col)
                except Exception as e:
                    print(f"[UPDATE ERROR] {db_col}: {e}")
            else:
                skipped_cols.append(db_col)

    conn.commit()
    conn.close()

    print(f"[UPDATE RESULT] Updated: {updated_cols} | Skipped: {skipped_cols}")
    return {"success": True, "updated": updated_cols, "skipped": skipped_cols}


    for front_key, db_col in mapping.items():
        if front_key in data and data[front_key] is not None:
            # só atualiza se a coluna realmente existe no banco
            if db_col.lower() in existing_cols:
                try:
                    cur.execute(
                        f"UPDATE clients SET {db_col} = ? WHERE id = ?",
                        (data[front_key], client_id),
                    )
                    updated_cols.append(db_col)
                except Exception as e:
                    print(f"[UPDATE ERROR] {db_col}: {e}")
            else:
                skipped_cols.append(db_col)

    conn.commit()
    conn.close()

    print(f"[UPDATE RESULT] Updated: {updated_cols} | Skipped: {skipped_cols}")
    return {"success": True, "updated": updated_cols, "skipped": skipped_cols}

# =========================
# Notes
# =========================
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
    if not content.strip():
        raise HTTPException(status_code=400, detail="Note content cannot be empty.")
    conn = get_conn()
    cur = conn.cursor()
    created_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    try:
        cur.execute(
            "INSERT INTO notes (client_id, content, created_at) VALUES (?,?,?)",
            (client_id, content.strip(), created_at)
        )
        conn.commit()
        return {"ok": True, "id": cur.lastrowid, "created_at": created_at}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to add note: {e}")
    finally:
        conn.close()

# === UPDATE A NOTE ===
@app.put("/api/notes/{note_id}")
def update_note(note_id: int, payload: dict):
    conn = get_conn()
    cur = conn.cursor()
    try:
        cur.execute("UPDATE notes SET content = ? WHERE id = ?", (payload.get("content", ""), note_id))
        conn.commit()
        return {"success": True, "message": "Note updated"}
    except Exception as e:
        conn.rollback()
        raise HTTPException(status_code=500, detail=f"Failed to update note: {e}")
    finally:
        conn.close()


# === DELETE A NOTE ===
@app.delete("/api/notes/{note_id}")
def delete_note(note_id: int):
    conn = get_conn()
    cur = conn.cursor()
    try:
        cur.execute("DELETE FROM notes WHERE id = ?", (note_id,))
        conn.commit()
        return {"success": True, "message": "Note deleted"}
    except Exception as e:
        conn.rollback()
        raise HTTPException(status_code=500, detail=f"Failed to delete note: {e}")
    finally:
        conn.close()


# =========================
# Call Planner (lista + atualização datas)
# =========================
def _parse_dt(s):
    if not s:
        return None
    s = str(s).strip()
    for fmt in ("%Y-%m-%d", "%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M", "%m/%d/%Y", "%d/%m/%Y"):
        try:
            return datetime.strptime(s, fmt)
        except Exception:
            pass
    return None

@app.get("/api/callplanner")
def api_callplanner():
    conn = get_conn()
    cur = conn.cursor()
    # Usa columns em lowercase (schema atual)
    cur.execute('SELECT id, customer_name, salesman, last_call, next_call FROM clients')
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()

    # filtra válidos (next_call com data parseável) e ordena
    for r in rows:
        r["_next_dt"] = _parse_dt(r.get("next_call"))
    rows = [r for r in rows if r["_next_dt"] is not None]
    rows.sort(key=lambda r: r["_next_dt"])

    return {
        "count": len(rows),
        "items": [
            {
                "id": r["id"],
                "customer_name": r.get("customer_name"),
                "salesman": r.get("salesman"),
                "last_call": r.get("last_call"),
                "next_call": r.get("next_call"),
            }
            for r in rows
        ]
    }

@app.post("/api/update_call_dates")
def update_call_dates(
    client_id: int = Form(...),
    last_call: Optional[str] = Form(None),
    next_call: Optional[str] = Form(None),
):
    def norm(v: Optional[str]) -> Optional[str]:
        if not v: return None
        v = v.strip()
        return v or None

    last_call_v = norm(last_call)
    next_call_v = norm(next_call)

    conn = get_conn()
    cur = conn.cursor()
    try:
        if last_call_v is not None and next_call_v is not None:
            cur.execute('UPDATE clients SET last_call=?, next_call=? WHERE id=?',
                        (last_call_v, next_call_v, client_id))
        elif last_call_v is not None:
            cur.execute('UPDATE clients SET last_call=? WHERE id=?',
                        (last_call_v, client_id))
        elif next_call_v is not None:
            cur.execute('UPDATE clients SET next_call=? WHERE id=?',
                        (next_call_v, client_id))
        conn.commit()
    except Exception as e:
        conn.rollback()
        raise HTTPException(status_code=500, detail=f"Failed to update dates: {e}")
    finally:
        conn.close()
    return {"ok": True}

# === ADD CLIENT PAGE ===
@app.get("/add_client", response_class=HTMLResponse)
def add_client_page(request: Request):
    return templates.TemplateResponse("add_client.html", {"request": request})


# === API TO CREATE A NEW CLIENT ===
from fastapi import Body, status
from fastapi.responses import JSONResponse

@app.post("/api/clients")
def create_client(payload: dict = Body(...)):
    """
    Adiciona um novo cliente à base de dados.
    Campos obrigatórios: customer_name, city, state, salesman, email.
    """
    required_fields = ["customer_name", "city", "state", "salesman", "email"]
    for field in required_fields:
        if field not in payload or not payload[field]:
            raise HTTPException(status_code=400, detail=f"Missing field: {field}")

    conn = get_conn()
    cur = conn.cursor()
    try:
        cur.execute("""
            INSERT INTO clients (customer_name, city, state, salesman, phone, email, is_customer)
            VALUES (?, ?, ?, ?, ?, ?, 1)
        """, (
            payload.get("customer_name"),
            payload.get("city"),
            payload.get("state"),
            payload.get("salesman"),
            payload.get("phone"),
            payload.get("email"),
        ))
        conn.commit()
        new_id = cur.lastrowid
        return JSONResponse(
            {"success": True, "id": new_id},
            status_code=status.HTTP_201_CREATED
        )
    except Exception as e:
        conn.rollback()
        raise HTTPException(status_code=500, detail=f"Error inserting client: {e}")
    finally:
        conn.close()
