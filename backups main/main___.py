
import os
import sqlite3
from datetime import datetime
from typing import Dict, Any, List, Optional
from collections import defaultdict

from fastapi import FastAPI, Query, HTTPException, Form, Body, Request
from fastapi.responses import HTMLResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

APP_DIR = os.path.dirname(os.path.abspath(__file__))
TEMPLATES_DIR = os.path.join(APP_DIR, "templates")
STATIC_DIR = os.path.join(APP_DIR, "static")
DB_PATH = os.environ.get("JACKAPP_DB") or os.environ.get("JACK_DB") or os.path.join(APP_DIR, "clients.db")

app = FastAPI(title="Jack App (Sales Manager + Call Planner)")

if os.path.isdir(STATIC_DIR):
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
templates = Jinja2Templates(directory=TEMPLATES_DIR) if os.path.isdir(TEMPLATES_DIR) else None

def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def row_to_dict(row: sqlite3.Row) -> Dict[str, Any]:
    return {k: row[k] for k in row.keys()}

@app.get("/", response_class=HTMLResponse)
def root(request: Request):
    if templates and os.path.isfile(os.path.join(TEMPLATES_DIR, "index.html")):
        return templates.TemplateResponse("index.html", {"request": request})
    html = f"""
    <html><head><title>Jack App</title></head><body style="font-family: Arial; padding: 24px;">
    <h1>Jack App</h1>
    <ul>
      <li><a href="/healthz">/healthz</a></li>
      <li><a href="/api/dbinfo">/api/dbinfo</a></li>
      <li><a href="/calls_ui">/calls_ui</a></li>
      <li><a href="/api/clients">/api/clients</a></li>
    </ul>
    </body></html>
    """
    return HTMLResponse(content=html, status_code=200)

@app.get("/client/{client_id}", response_class=HTMLResponse)
def client_ui(request: Request, client_id: int):
    if templates and os.path.isfile(os.path.join(TEMPLATES_DIR, "client.html")):
        return templates.TemplateResponse("client.html", {"request": request, "client_id": client_id})

    html = f"""
    <!doctype html>
    <html>
    <head>
      <meta charset="utf-8"/>
      <title>Cliente {client_id}</title>
      <link rel="stylesheet" href="/static/calls.css"/>
      <style>
        body {{ font-family: Arial, sans-serif; padding: 20px; }}
        .cp-card {{ background:#fff; border:1px solid #eee; border-radius:16px; padding:16px; margin:10px 0; }}
        .muted {{ color:#555; }}
      </style>
    </head>
    <body>
      <h1>Cliente #{client_id}</h1>
      <div id="client" class="cp-card">Carregando...</div>
      <div style="margin:12px 0;">
        <a href="/calls_ui?client_id={client_id}">Agendar ligação</a> ·
        <a href="/calls_ui">Abrir Call Planner</a>
      </div>

      <h2>Próximas ligações</h2>
      <div id="next-calls"></div>

      <script>
      (async () => {{
        try {{
          const c = await fetch('/api/client/{client_id}');
          if (!c.ok) throw new Error(await c.text());
          const cli = await c.json();
          const el = document.getElementById('client');
          el.innerHTML = `
            <div><strong>Customer Name:</strong> ${{cli["Customer Name"] ?? ''}}</div>
            <div><strong>Contact:</strong> ${{cli["Name of Contact"] ?? ''}}</div>
            <div><strong>Email:</strong> ${{cli["Email"] ?? ''}}</div>
            <div><strong>Phone:</strong> ${{cli["Phone"] ?? ''}}</div>
            <div><strong>City/State:</strong> ${{cli["City"] ?? ''}} / ${{cli["State"] ?? ''}}</div>
            <div><strong>Status:</strong> ${{cli["Status"] ?? ''}}</div>
            <div class="muted">C. Code: ${{cli["C. Code"] ?? ''}} · Is Customer: ${{cli["Is Customer"] ?? ''}}</div>
          `;

          const r = await fetch('/calls?client_id={client_id}&status=scheduled');
          const calls = await r.json();
          const cont = document.getElementById('next-calls');
          cont.innerHTML = (calls || []).map(item => {{
            const due = (item.due_at || '').replace('T',' ').slice(0,16);
            return `
              <div class="cp-card">
                <strong>${{item.title}}</strong> — ${{due}} (${{item.duration_minutes}} min)
                <div class="muted">Prioridade: ${{item.priority}} · Recorrência: ${{item.recurrence}}</div>
                <a href="/calls_ui/detail?id=${{item.id}}">ver</a>
              </div>`;
          }}).join('') || '<em>Nenhuma ligação agendada.</em>';
        }} catch (err) {{
          document.getElementById('client').innerText = 'Erro: ' + err;
        }}
      }})();
      </script>
    </body>
    </html>
    """
    return HTMLResponse(html, status_code=200)

@app.get("/healthz")
def healthz():
    return {"ok": True}

@app.get("/api/dbinfo")
def api_dbinfo():
    conn = get_conn()
    cur = conn.cursor()
    try:
        cur.execute("PRAGMA database_list;")
        dblist = cur.fetchall()
        sqlite_path = dblist[0][2] if dblist else os.path.abspath(DB_PATH)
    except Exception:
        sqlite_path = os.path.abspath(DB_PATH)

    def pragma_table(name: str):
        try:
            cur.execute(f"PRAGMA table_info({name})")
            return [dict(r) for r in cur.fetchall()]
        except Exception:
            return []

    try:
        cur.execute("SELECT COUNT(*) FROM clients")
        total_clients = cur.fetchone()[0]
    except Exception as e:
        total_clients = f"erro: {e}"

    data = {
        "resolved_DB_PATH": os.path.abspath(DB_PATH),
        "sqlite_path": sqlite_path,
        "clients_count": total_clients,
        "clients_columns": pragma_table("clients"),
        "notes_columns": pragma_table("notes"),
        "call_plans_columns": pragma_table("call_plans"),
        "call_outcomes_columns": pragma_table("call_outcomes"),
    }
    conn.close()
    return data

@app.get("/calls_ui", response_class=HTMLResponse)
def calls_ui(request: Request):
    if templates and os.path.isfile(os.path.join(TEMPLATES_DIR, "calls_index.html")):
        return templates.TemplateResponse("calls_index.html", {"request": request})
    return HTMLResponse("<h2>calls_index.html não encontrado.</h2>", status_code=200)

@app.get("/calls_ui/detail", response_class=HTMLResponse)
def calls_ui_detail(request: Request, id: int):
    if templates and os.path.isfile(os.path.join(TEMPLATES_DIR, "call_detail.html")):
        return templates.TemplateResponse("call_detail.html", {"request": request, "id": id})
    return HTMLResponse("<h2>call_detail.html não encontrado.</h2>", status_code=200)

@app.get("/favicon.ico")
def favicon():
    return Response(status_code=204)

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

def _load_clients_colmap() -> Dict[str, Optional[str]]:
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

def _value_from(row: Dict[str, Any], candidates: List[Optional[str]]) -> Optional[Any]:
    for c in candidates:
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

try:
    _load_clients_colmap()
except Exception as e:
    print("[main] Warning: couldn't map clients columns yet:", e)

def _has_token(v: Optional[str], token: str) -> bool:
    if v is None: return False
    token = token.lower()
    s = str(v).lower()
    return token in s or token.replace(" ", "") in s.replace(" ", "")

def _boolish(v) -> bool:
    if v is None: return False
    if isinstance(v, (int, float)): return int(v) != 0
    s = str(v).strip().lower()
    if s in {"1","true","yes","y","sim"}: return True
    if s in {"0","false","no","n","não","nao"}: return False
    return any(tok in s for tok in ["customer","cliente"])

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
    try:
        conn = get_conn()
        cur = conn.cursor()
        cur.execute("SELECT * FROM clients")
        rows = [row_to_dict(r) for r in cur.fetchall()]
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

        if exclude_keywords:
            toks = [t.strip().lower() for t in exclude_keywords.split(",") if t.strip()]
            hay = " ".join([str(v or "") for v in nr.values()]).lower()
            if any(t in hay for t in toks):
                continue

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
            return False

        if exclude_mailchimp and token_hit("mailchimp"):
            continue
        if exclude_closed and token_hit("closed"):
            continue
        if exclude_inactive and token_hit("inactive"):
            continue
        if exclude_duplicate and token_hit("duplicate"):
            continue

        if only_customers:
            ic = nr.get("Is Customer")
            if not _boolish(ic):
                if not nr.get("C. Code"):
                    continue

        items.append(nr)

    if state:
        items = [x for x in items if (str(x.get("State") or "").upper() == state.upper())]

    total_visible = len(items)
    visible_customers = sum(1 for x in items if (_boolish(x.get("Is Customer")) or x.get("C. Code")))

    return {
        "count": total_visible,
        "items": items,
        "visible": total_visible,
        "visible_customers": visible_customers,
    }

@app.get("/api/client/{client_id}")
def get_client(client_id: int):
    conn = get_conn()
    cur = conn.cursor()
    try:
        cur.execute('SELECT * FROM clients WHERE "id" = :v', {"v": client_id})
        row = cur.fetchone()
        if row:
            d = row_to_dict(row); conn.close(); return normalize_row(d)
    except Exception:
        pass
    try:
        cur.execute('SELECT * FROM clients WHERE "code" = :v', {"v": client_id})
        row = cur.fetchone()
        if row:
            d = row_to_dict(row); conn.close(); return normalize_row(d)
    except Exception:
        pass
    conn.close()
    raise HTTPException(status_code=404, detail="Customer not found.")

# Call Planner router
try:
    from call_planner import router as call_planner_router
    app.include_router(call_planner_router, prefix="/calls", tags=["Call Planner"])
except Exception as e:
    @app.get("/calls_router_status")
    def calls_router_status():
        return {"ok": False, "detail": f"call_planner router não carregado: {e}"}
