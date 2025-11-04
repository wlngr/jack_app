# Option A — Non-destructive AI Add-on (FastAPI + SQLite)

This package contains:
- `01_create_ai_tables.sql` — migration that creates *new* AI tables (no changes to `clients`).
- `ai_service.py` — a FastAPI router (`/ai/*`) you can include behind a feature flag.

## 1) Backup first (recommended)
PowerShell:
```
$ts = Get-Date -Format "yyyy-MM-dd_HHmmss"
Copy-Item "C:\Users\stati\Desktop\jack_app\app\clients.db" "C:\Users\stati\Desktop\jack_app\backup\clients_$ts.db"
Compress-Archive -Path "C:\Users\stati\Desktop\jack_app\app\*" -DestinationPath "C:\Users\stati\Desktop\jack_app\backup\jack_app_$ts.zip"
```

## 2) Apply migration
Open a terminal in your app folder (where `clients.db` lives) and run (any one option):

**Option A (sqlite3 CLI):**
```
sqlite3 clients.db ".read 01_create_ai_tables.sql"
```

**Option B (Python one-liner):**
```python
import sqlite3, pathlib
sql = pathlib.Path("01_create_ai_tables.sql").read_text(encoding="utf-8")
con = sqlite3.connect("clients.db"); con.executescript(sql); con.commit(); con.close()
```

## 3) Add the router (feature-flagged) to `main.py`
At the top:
```python
import os
AI_ENABLED = os.getenv("AI_ENABLED", "false").lower() == "true"
```

Where you create the FastAPI app:
```python
from fastapi import FastAPI
app = FastAPI()
```

Include the router **only if the flag is on**:
```python
if AI_ENABLED:
    from ai_service import router as ai_router
    app.include_router(ai_router)
```

Ensure the database path is discoverable via env (optional):
```
setx JACKAPP_DB "C:\Users\stati\Desktop\jack_app\app\clients.db"
```

## 4) Place files
Copy:
- `01_create_ai_tables.sql` to your app root (next to `clients.db`), and
- `ai_service.py` next to your `main.py`.

## 5) Front-end (minimal, optional)
On the client detail page (`client.html`), you can add buttons like:
```html
<button id="ai-reindex">Atualizar IA</button>
<button id="ai-status">Ver status IA</button>
<div id="ai-output"></div>

<script>
const clientId = {{ client.id }}; // ajuste à sua template engine

document.getElementById('ai-reindex').onclick = async () => {
  const r = await fetch('/ai/reindex', {
    method: 'POST',
    headers: {'Content-Type':'application/json'},
    body: JSON.stringify({ client_id: clientId })
  });
  const j = await r.json();
  document.getElementById('ai-output').textContent = JSON.stringify(j, null, 2);
};

document.getElementById('ai-status').onclick = async () => {
  const r = await fetch(`/ai/status?client_id=${clientId}`);
  const j = await r.json();
  document.getElementById('ai-output').textContent = JSON.stringify(j, null, 2);
};
</script>
```

If you want a quick *notes preview* (without writing to DB):
```html
<textarea id="ai-notes" rows="4" placeholder="Cole notas aqui para pré-visualizar"></textarea>
<button id="ai-preview">Pré-visualizar IA</button>
<script>
document.getElementById('ai-preview').onclick = async () => {
  const txt = document.getElementById('ai-notes').value;
  const r = await fetch('/ai/preview', {
    method: 'POST', headers: {'Content-Type':'application/json'},
    body: JSON.stringify({ notes_text: txt })
  });
  const j = await r.json();
  document.getElementById('ai-output').textContent = JSON.stringify(j, null, 2);
};
</script>
```

## 6) Run
Set the flag and start:
```
set AI_ENABLED=true
uvicorn main:app --reload
```

Endpoints available (when flag is true):
- `POST /ai/preview` → `{ ai_summary, suggested_next_action }`
- `POST /ai/reindex` → recompute and store AI info for one client
- `GET  /ai/status?client_id=123` → latest AI snapshot for that client

## 7) Rollback
- Turn off: `set AI_ENABLED=false` → router is not loaded.
- Ignore/delete the *new* AI tables (`ai_results`, `note_summaries`). Your original app continues unaffected.

## Notes
- `ai_service.py` performs idempotent table checks to avoid runtime errors even if migration wasn't run.
- No third‑party ML dependencies are required; logic is placeholder/heuristic and safe to evolve later.
