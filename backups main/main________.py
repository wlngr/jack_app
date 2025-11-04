
import os
import sqlite3
from datetime import datetime
from typing import Optional
from fastapi import FastAPI, Request, Body, Query, Form, HTTPException, status
from fastapi.responses import HTMLResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

app = FastAPI(title="Jack App (Sales Manager + Call Planner)")

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "clients.db")
TEMPLATES_DIR = os.path.join(BASE_DIR, "templates")
STATIC_DIR = os.path.join(BASE_DIR, "static")

if os.path.isdir(STATIC_DIR):
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
templates = Jinja2Templates(directory=TEMPLATES_DIR) if os.path.isdir(TEMPLATES_DIR) else None

def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

# ---------------- Root & basic pages ----------------
@app.get("/", response_class=HTMLResponse)
def home(request: Request):
    if templates and os.path.isfile(os.path.join(TEMPLATES_DIR, "index.html")):
        return templates.TemplateResponse("index.html", {"request": request})
    # fallback simples
    return HTMLResponse('''
    <html><body style="font-family:Arial;padding:20px">
      <h2>Jack App</h2>
      <p><a href="/api/clients">/api/clients</a></p>
      <p><a href="/calls_ui" target="_blank">/calls_ui</a></p>
      <script src="/static/call_planner_button.js"></script>
    </body></html>
    ''', status_code=200)

@app.get("/index", response_class=HTMLResponse)
def index(request: Request):
    return home(request)

# Serve a página do cliente (corrige 404 em /client/{id})
@app.get("/client/{client_id}", response_class=HTMLResponse)
def client_page(request: Request, client_id: int):
    # Se existir template client.html, renderiza
    if templates and os.path.isfile(os.path.join(TEMPLATES_DIR, "client.html")):
        return templates.TemplateResponse("client.html", {"request": request, "client_id": client_id})
    # Fallback mínimo
    return HTMLResponse(f'''
    <html><body style="font-family:Arial;padding:20px">
      <h2>Client #{client_id}</h2>
      <div id="content">Loading...</div>
      <script>
      fetch('/api/client/{client_id}').then(r=>r.json()).then(j=>{{
        document.getElementById('content').textContent = JSON.stringify(j,null,2);
      }});
      </script>
    </body></html>
    ''', status_code=200)

# Call Planner UI (corrige 404 em /calls_ui)
@app.get("/calls_ui", response_class=HTMLResponse)
def calls_ui():
    # UI simples para listar calls por client_id
    return HTMLResponse('''
    <!doctype html><html><head><meta charset="utf-8"/>
    <title>Call Planner</title>
    <meta name="viewport" content="width=device-width,initial-scale=1"/>
    <style>
      body{font-family:Arial,Helvetica,sans-serif;margin:0;padding:18px;}
      input,button{padding:6px 10px;border-radius:8px;border:1px solid #ddd;}
      .row{margin:8px 0;}
      .card{border:1px solid #eee;border-radius:12px;padding:10px;margin:8px 0;}
    </style>
    </head><body>
      <h1>📞 Call Planner</h1>
      <div class="row">
        <label>Client ID: <input id="cid" type="number" min="1" /></label>
        <button id="load">Load calls</button>
      </div>
      <div id="summary" class="row">Summary: ...</div>
      <div id="list"></div>

      <script>
        async function loadSummary(){
          try{
            const r = await fetch('/api/calls/summary');
            const j = await r.json();
            document.getElementById('summary').textContent = `Calls today: ${j.today} · overdue: ${j.overdue}`;
          }catch(e){ document.getElementById('summary').textContent='Summary unavailable'; }
        }
        async function loadCalls(cid){
          const r = await fetch('/api/client/'+cid+'/calls');
          const j = await r.json();
          const list = document.getElementById('list');
          list.innerHTML = (j.items||[]).map(it => {
            const due = String(it.due_at||'').replace('T',' ').slice(0,16);
            return `<div class="card"><strong>${it.title||'Call'}</strong> — ${due}</div>`;
          }).join('') || '<em>No calls.</em>';
        }
        document.getElementById('load').addEventListener('click', ()=>{
          const cid = document.getElementById('cid').value;
          if(!cid){ alert('Enter client id'); return; }
          loadCalls(cid);
        });
        loadSummary();
        // auto-preencher via query ?client_id=
        const qs=new URLSearchParams(location.search);
        const qcid=qs.get('client_id');
        if(qcid){ document.getElementById('cid').value=qcid; loadCalls(qcid); }
      </script>
    </body></html>
    ''', status_code=200)

@app.get("/favicon.ico")
def favicon():
    return Response(status_code=204)

@app.get("/healthz")
def healthz():
    return {"ok": True}

# ---------------- API: Clients ----------------
@app.get("/api/clients")
def api_clients(search: Optional[str] = None):
    if not os.path.exists(DB_PATH):
        return {"count": 0, "items": []}
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT * FROM clients")
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return {"count": len(rows), "items": rows}

@app.get("/api/client/{client_id}")
def api_client(client_id: int):
    if not os.path.exists(DB_PATH):
        raise HTTPException(status_code=404, detail="DB not found")
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT * FROM clients WHERE id=:id", {"id": client_id})
    row = cur.fetchone()
    conn.close()
    if not row:
        raise HTTPException(status_code=404, detail="Client not found")
    return dict(row)

# ---------------- API: Notes ----------------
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

# ---------------- API: Calls ----------------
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
