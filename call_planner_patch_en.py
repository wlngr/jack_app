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
        items.append({
            "client_id": r.get(id_col),
            "customer_name": r.get(name_col),
            "next_call": dt.strftime("%Y-%m-%d %H:%M"),
            "salesman": r.get(salesman_col),
            "state": r.get(state_col),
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
      </style>
    </head><body>
      <h1>📞 Call Planner</h1>
      <div class="row">
        <button id="btn-upcoming">Next 60 days</button>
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
          list.innerHTML = j.items.map(it => {
            return `<div class="card">
              <div><strong>${it.customer_name || '(no name)'}</strong></div>
              <div class="pill">${it.next_call || ''}</div>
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
      </script>
    </body></html>
    """, status_code=200)
# ==== END: CALL PLANNER FIX ====
