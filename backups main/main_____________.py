
import os
import sqlite3
from typing import Optional, Dict, Any, List
from collections import defaultdict
from datetime import datetime

from fastapi import FastAPI, Request, HTTPException, Query, Body, Form, status
from fastapi.responses import HTMLResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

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
    html = """
    <html><head><title>Jack App</title></head>
    <body style="font-family: Arial; padding: 22px;">
      <h1>Jack App</h1>
      <ul>
        <li><a href="/healthz">/healthz</a></li>
        <li><a href="/api/dbinfo">/api/dbinfo</a></li>
        <li><a href="/calls_ui" target="_blank">/calls_ui (Call Planner)</a></li>
        <li><a href="/api/clients">/api/clients</a></li>
      </ul>
      <script src="/static/call_planner_button.js"></script>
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
    cur.execute("INSERT INTO notes (client_id, content, created_at) VALUES (?,?,?)",
                (client_id, content, datetime.now().isoformat(timespec="seconds")))
    conn.commit()
    note_id = cur.lastrowid
    conn.close()
    return {"ok": True, "id": note_id}

@app.put("/api/notes/{note_id}")
def edit_note(note_id: int, content: str = Form(...)):
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("UPDATE notes SET content=?, updated_at=? WHERE id=?",
                (content, datetime.now().isoformat(timespec="seconds"), note_id))
    conn.commit()
    conn.close()
    return {"ok": True, "id": note_id}

# -------------------- CALL PLANNER INTEGRAÇÃO --------------------
@app.patch("/api/client/{client_id}/calls")
def update_client_calls(client_id: int, payload: dict = Body(...)):
    conn = get_conn()
    cur = conn.cursor()
    fields, params = [], {"id": client_id}
    if "last_call" in payload:
        fields.append("last_call=:last")
        params["last"] = payload["last_call"]
    if "next_call" in payload:
        fields.append("next_call=:next")
        params["next"] = payload["next_call"]
    if fields:
        sql = f"UPDATE clients SET {', '.join(fields)} WHERE id=:id"
        cur.execute(sql, params)
        conn.commit()
    conn.close()
    return {"ok": True}

@app.post("/api/client/{client_id}/quick_call", status_code=status.HTTP_201_CREATED)
def quick_call(client_id: int, payload: dict = Body(...)):
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("INSERT INTO calls (client_id, title, due_at, created_at) VALUES (?,?,?,?)",
                (client_id, payload.get("title","Call"),
                 payload.get("due_at", datetime.now().isoformat(timespec="seconds")),
                 datetime.now().isoformat(timespec="seconds")))
    conn.commit()
    call_id = cur.lastrowid
    conn.close()
    return {"ok": True, "id": call_id}

@app.get("/api/client/{client_id}/calls")
def client_calls(client_id: int):
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT * FROM calls WHERE client_id=:id ORDER BY due_at ASC", {"id": client_id})
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return {"count": len(rows), "items": rows}

@app.get("/api/calls/summary")
def calls_summary():
    today = datetime.now().strftime("%Y-%m-%d")
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT COUNT(1) FROM calls WHERE date(due_at)=:d", {"d": today})
    cnt_today = cur.fetchone()[0]
    cur.execute("SELECT COUNT(1) FROM calls WHERE date(due_at)<:d", {"d": today})
    cnt_overdue = cur.fetchone()[0]
    conn.close()
    return {"today": cnt_today, "overdue": cnt_overdue}

# ---------------- Call Planner UI (SAFE f-string) ----------------
@app.get("/calls_ui", response_class=HTMLResponse)
def calls_ui(client_id: Optional[int] = None):
    js_client_id = client_id if client_id is not None else 'null'
    return HTMLResponse(f"""
    <!doctype html><html><head><meta charset="utf-8"/>
      <title>Call Planner</title>
      <meta name="viewport" content="width=device-width,initial-scale=1"/>
      <style>
        body {{ font-family: Arial,Helvetica,sans-serif; margin:0; padding:18px; }}
        input,button {{ padding:6px 10px; border-radius:8px; border:1px solid #ddd; }}
        .row {{ margin:8px 0; }}
        .card {{ border:1px solid #eee; border-radius:12px; padding:10px; margin:8px 0; }}
      </style>
    </head><body>
      <h1>📞 Call Planner</h1>
      <div class="row">
        <label>Client ID:
          <input id="cid" type="number" min="1"/>
        </label>
        <button id="load">Load calls</button>
      </div>
      <div id="summary" class="row">Summary: …</div>
      <div id="list"></div>
      <script>
        const clientId = {js_client_id};
        if (clientId !== null) {{
          document.getElementById('cid').value = clientId;
        }}

        async function loadSummary() {{
          try {{
            const r = await fetch('/api/calls/summary');
            const j = await r.json();
            document.getElementById('summary').textContent =
              `Calls today: ${{j.today}} · overdue: ${{j.overdue}}`;
          }} catch (e) {{
            document.getElementById('summary').textContent = 'Summary unavailable';
          }}
        }}

        async function loadCalls(cid) {{
          const url = cid ? `/api/client/${{cid}}/calls` : '/api/clients';
          const r = await fetch(url);
          const j = await r.json();
          const list = document.getElementById('list');
          if (Array.isArray(j.items)) {{
            list.innerHTML = j.items.map(it => {{
              const due = String(it.due_at||'').replace('T',' ').slice(0,16);
              return `<div class="card"><strong>${{it.title||'Call'}}</strong> — ${{due}}</div>`;
            }}).join('') || '<em>No calls.</em>';
          }} else if (Array.isArray(j)) {{
            list.innerHTML = j.map(it => `<div class="card">${{JSON.stringify(it)}}</div>`).join('');
          }} else {{
            list.innerHTML = '<em>No data.</em>';
          }}
        }}

        document.getElementById('load').addEventListener('click', () => {{
          const cid = document.getElementById('cid').value;
          if (!cid) {{ alert('Enter client id'); return; }}
          loadCalls(cid);
        }});

        (function() {{
          const qs = new URLSearchParams(location.search);
          const qcid = qs.get('client_id');
          if (qcid) {{
            document.getElementById('cid').value = qcid;
            loadCalls(qcid);
          }} else if (clientId !== null) {{
            loadCalls(clientId);
          }}
        }})();

        loadSummary();
      </script>
    </body></html>
    """, status_code=200)
# ==== BEGIN: CALL PLANNER FIX (drop-in, EN-only UI) ====
import datetime
import re
import os
from datetime import date, timedelta, time
from fastapi.responses import HTMLResponse
from fastapi import HTTPException

def _cp_pick_col(conn, table: str, candidates, default=None):
    """Return the *actual* column name in DB (preserving case/spaces) that matches
    any of the lowercase candidates; else return default."""
    try:
        cur = conn.cursor()
        cur.execute(f"PRAGMA table_info({table})")
        rows = cur.fetchall()
        # map lower->original
        m = {str(r[1]).lower(): str(r[1]) for r in rows}
        for cand in [c.lower() for c in candidates]:
            if cand in m:
                return m[cand]
    except Exception:
        pass
    return default

def _cp_parse_date(s: str):
    if not s:
        return None
    s = str(s).strip()
    s = s.replace("T", " ").replace("/", "-")
    fmts = [
        "%Y-%m-%d",
        "%Y-%m-%d %H:%M",
        "%Y-%m-%d %H:%M:%S",
        "%m-%d-%Y",
        "%m-%d-%Y %H:%M",
        "%m-%d-%Y %H:%M:%S",
        "%d-%m-%Y",
        "%d-%m-%Y %H:%M",
        "%d-%m-%Y %H:%M:%S",
    ]
    for f in fmts:
        try:
            return datetime.datetime.strptime(s, f)
        except Exception:
            continue
    m = re.search(r"(20\d{2})[-](\d{1,2})[-](\d{1,2})", s)
    if m:
        y, mm, dd = int(m.group(1)), int(m.group(2)), int(m.group(3))
        try:
            return datetime.datetime(y, mm, dd)
        except Exception:
            return None
    return None

@app.get("/api/planner/upcoming")
def api_planner_upcoming(days: int = 60, limit: int = 200):
    if not os.path.exists(DB_PATH):
        return {"count": 0, "items": []}
    conn = get_conn()
    cur = conn.cursor()
    try:
        cur.execute("SELECT * FROM clients")
        rows = [dict(r) for r in cur.fetchall()]
    except Exception as e:
        conn.close()
        raise HTTPException(status_code=500, detail=f"Error reading clients: {e}")

    # resolve column names directly from DB (no COL dependency)
    id_col       = _cp_pick_col(conn, "clients", ["id","rowid"], "id")
    name_col     = _cp_pick_col(conn, "clients", ["customer name","customer_name","name","company","company name"], "customer name")
    salesman_col = _cp_pick_col(conn, "clients", ["salesman","rep","representative","sales rep","salesperson"], "salesman")
    state_col    = _cp_pick_col(conn, "clients", ["state","estado","uf"], "state")
    next_call_col= _cp_pick_col(conn, "clients", ["next call","next_call","nextcall","nc"], None)

    today = datetime.datetime.combine(date.today(), time.min)
    horizon = today + timedelta(days=max(1, min(365, int(days))))
    items = []

    for r in rows:
        raw_next = r.get(next_call_col) if next_call_col else None
        dt = _cp_parse_date(raw_next) if raw_next else None
        if not dt:
            continue
        if not (today <= dt <= horizon):
            continue
        # compute status
        status = "upcoming"
        today_start = today
        today_end = today + timedelta(days=1) - timedelta(milliseconds=1)
        if dt < today_start:
            status = "overdue"
        elif dt <= today_end:
            status = "today"
        else:
            status = "upcoming"
        items.append({
            "client_id": r.get(id_col),
            "customer_name": r.get(name_col),
            "next_call": dt.strftime("%Y-%m-%d %H:%M"),
            "salesman": r.get(salesman_col),
            "state": r.get(state_col),
            "status": status,
        })

    items.sort(key=lambda x: (x["next_call"], str(x.get("customer_name") or "")))
    if limit:
        items = items[:max(1, min(5000, int(limit)))]
    return {"count": len(items), "items": items}

@app.get("/api/planner/overdue")
def api_planner_overdue(limit: int = 200):
    if not os.path.exists(DB_PATH):
        return {"count": 0, "items": []}
    conn = get_conn()
    cur = conn.cursor()
    try:
        cur.execute("SELECT * FROM clients")
        rows = [dict(r) for r in cur.fetchall()]
    except Exception as e:
        conn.close()
        raise HTTPException(status_code=500, detail=f"Error reading clients: {e}")

    id_col       = _cp_pick_col(conn, "clients", ["id","rowid"], "id")
    name_col     = _cp_pick_col(conn, "clients", ["customer name","customer_name","name","company","company name"], "customer name")
    salesman_col = _cp_pick_col(conn, "clients", ["salesman","rep","representative","sales rep","salesperson"], "salesman")
    state_col    = _cp_pick_col(conn, "clients", ["state","estado","uf"], "state")
    next_call_col= _cp_pick_col(conn, "clients", ["next call","next_call","nextcall","nc"], None)

    today = datetime.datetime.combine(date.today(), time.min)
    items = []

    for r in rows:
        raw_next = r.get(next_call_col) if next_call_col else None
        dt = _cp_parse_date(raw_next) if raw_next else None
        if not dt:
            continue
        if dt >= today:
            continue  # only overdue < today
        items.append({
            "client_id": r.get(id_col),
            "customer_name": r.get(name_col),
            "next_call": dt.strftime("%Y-%m-%d %H:%M"),
            "salesman": r.get(salesman_col),
            "state": r.get(state_col),
            "status": "overdue",
        })

    items.sort(key=lambda x: (x["next_call"], str(x.get("customer_name") or "")))
    if limit:
        items = items[:max(1, min(5000, int(limit)))]
    return {"count": len(items), "items": items}

@app.get("/planner", response_class=HTMLResponse)
def planner():
    return HTMLResponse("""
    <!doctype html><html><head><meta charset="utf-8"/>
      <title>Call Planner</title>
      <meta name="viewport" content="width=device-width,initial-scale=1"/>
      <style>
        body { font-family: Arial, Helvetica, sans-serif; margin:0; padding:18px; }
        .row { margin:8px 0; display:flex; gap:8px; align-items:center; flex-wrap:wrap; }
        input,button,select { padding:6px 10px; border-radius:8px; border:1px solid #ddd; }
        .card { border:1px solid #eee; border-radius:12px; padding:10px; margin:8px 0; }
        .pill { padding:2px 8px; border-radius:999px; background:#eef; font-size:12px; }
        .grid { display:grid; grid-template-columns: 1fr 1fr; gap:10px; }
        @media(max-width:900px){ .grid{ grid-template-columns: 1fr; } }
      
        /* status badges (brighter yellow + lighter green) */
        .status { padding:2px 8px; border-radius:999px; font-size:12px; font-weight:600; border:1px solid transparent; }
        .status-green  { background:#E9F9EF; color:#0A6F2F; border-color:#CFEEE0; }
        .status-yellow { background:#FFF9C4; color:#6B5A00; border-color:#FFE98A; }
        .status-red    { background:#FDECEA; color:#B3261E; border-color:#F5C2C7; }
    </style>
    </head><body>
      <h1>📞 Call Planner</h1>
      <div class="row">
        <button id="btn-upcoming">Show next <span id="applyDays">60</span> days</button>
        <button id="btn-today">Today</button>
        <button id="btn-overdue">Overdue</button>
        <label>Days: <input id="days" type="number" min="1" max="365" value="60"/></label>
        <label>Limit: <input id="limit" type="number" min="1" max="2000" value="200"/></label>
        <a href="/" style="margin-left:auto">← Home</a>
      </div>
      <div id="meta" class="row"></div>
      <div id="list" class="grid"></div>

      <script>
        async function load(url){
          const list = document.getElementById('list');
          list.innerHTML = '<em>Loading…</em>';
          const r = await fetch(url);
          const j = await r.json();
          document.getElementById('meta').textContent = `Total: ${j.count}`;
          if (!Array.isArray(j.items) || j.items.length === 0){
            list.innerHTML = '<em>No calls.</em>';
            return;
          }
          
          // compute fallback status on client if API didn't send it
          function computeStatusFromDate(nextStr){
            if(!nextStr) return 'today';
            const s = String(nextStr).trim().replace(' ', 'T');
            const d = new Date(s);
            if (isNaN(d.getTime())) return 'today';
            const now = new Date();
            const today = new Date(now.getFullYear(), now.getMonth(), now.getDate());
            const target = new Date(d.getFullYear(), d.getMonth(), d.getDate());
            if (target < today) return 'overdue';
            if (+target === +today) return 'today';
            return 'upcoming';
          }
          list.innerHTML = j.items.map(it => {
            const status = it.status || computeStatusFromDate(it.next_call);
            const cls = status === 'overdue' ? 'status-red'
                     : status === 'today'   ? 'status-yellow'
                     : 'status-green';
            const label = status === 'overdue' ? 'Overdue'
                       : status === 'today'   ? 'Today'
                       : 'Upcoming';
            return `<div class="card">
              <div><strong>${it.customer_name || '(no name)'}</strong></div>
              <div>
                <span class="status ${cls}">${label}</span>
                <span class="pill" style="margin-left:6px;">${it.next_call || ''}</span>
              </div>
              <div>${it.state || ''} · ${it.salesman || ''}</div>
              <div><a href="/client/${it.client_id}" target="_blank" rel="noopener">open customer</a></div>
            </div>`;
          }).join('');
    
        }

        function upcoming(){
          const days = document.getElementById('days').value || 60;
          const limit = document.getElementById('limit').value || 200;
          load(`/api/planner/upcoming?days=${days}&limit=${limit}`);
        }
        function today(){
          const limit = document.getElementById('limit').value || 200;
          load(`/api/planner/upcoming?days=1&limit=${limit}`);
        }
        function overdue(){
          const limit = document.getElementById('limit').value || 200;
          load(`/api/planner/overdue?limit=${limit}`);
        }

        document.getElementById('btn-upcoming').onclick = upcoming;
        document.getElementById('btn-today').onclick = today;
        document.getElementById('btn-overdue').onclick = overdue;


        upcoming();
from inventory_api import router as inventory_router
app.include_router(inventory_router, prefix="/api")


      </script>
    </body></html>
    """, status_code=200)
# ==== END: CALL PLANNER FIX ====

