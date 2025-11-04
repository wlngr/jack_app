from fastapi import FastAPI, Request, HTTPException, Query
from fastapi.responses import HTMLResponse, RedirectResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from typing import Optional
import os
import re

import db  # expects db.py in same folder

BASE_DIR = os.path.dirname(__file__)
templates = Jinja2Templates(directory=os.path.join(BASE_DIR, "templates"))

app = FastAPI()

# Static files
static_dir = os.path.join(BASE_DIR, "static")
if os.path.isdir(static_dir):
    app.mount("/static", StaticFiles(directory=static_dir), name="static")

# Optional favicon to avoid 404s
@app.get("/favicon.ico", include_in_schema=False)
async def favicon():
    ico_path = os.path.join(BASE_DIR, "favicon.ico")
    if os.path.exists(ico_path):
        return FileResponse(ico_path)
    return HTMLResponse(status_code=204)

def _bool(val) -> bool:
    if isinstance(val, bool):
        return val
    if val is None:
        return False
    return str(val).lower() in {"1", "true", "on", "yes", "y"}

# ---------- Helpers for index-only server-side filtering (kept for completeness) ----------
SEARCH_KEYS = [
    # Company names
    "Customer Name","Company Name","Company","Customer",
    # Contact
    "Contact Name","Name of Contact",
    # Common identifiers
    "C. Code","Code","Phone","Email",
    # Location
    "City","State",
]

def _matches_search(item: dict, term: str) -> bool:
    if not term:
        return True
    t = term.lower()
    for k, v in (item or {}).items():
        if k in SEARCH_KEYS and isinstance(v, str) and t in v.lower():
            return True
    return False

def _apply_exclude_keywords(items, exclude_kw: str):
    if not exclude_kw:
        return items
    kw = exclude_kw.lower()
    filtered = []
    for c in (items or []):
        has_kw = False
        for v in c.values() if isinstance(c, dict) else []:
            if isinstance(v, str) and kw in v.lower():
                has_kw = True
                break
        if not has_kw:
            filtered.append(c)
    return filtered

def _safe_exclude_keywords(search: str, state: str, exclude_keywords: str) -> str:
    # 1) First load: ignore excludes
    if not (search or "").strip() and not (state or "").strip():
        return ""
    # 2) Don't self-exclude
    if exclude_keywords and search and exclude_keywords.lower().strip() == search.lower().strip():
        return ""
    return (exclude_keywords or "").strip()

# -------- Robust coercion for int query params (prevents 422) --------
def _coerce_int(val, default=0, minimum=None):
    """Extracts an integer from messy strings like '5http://...'.
    Returns default if nothing numeric is found. Applies minimum if set."""
    try:
        n = int(val)
    except Exception:
        m = re.search(r'-?\d+', str(val))
        n = int(m.group(0)) if m else default
    if minimum is not None and n < minimum:
        n = minimum
    return n

# -----------------------------------------------------------------------------------------

@app.get("/", response_class=HTMLResponse)
async def root():
    return RedirectResponse(url="/index")

@app.get("/index", response_class=HTMLResponse)
async def index(
    request: Request,
    search: str = "",
    state: str = "",
    only_customers: bool = False,
    exclude_mailchimp: bool = False,
    exclude_closed: bool = False,
    exclude_inactive: bool = False,
    exclude_duplicate: bool = False,
    exclude_keywords: str = "",
    v: Optional[str] = Query(None),  # aceita ?v=... sem exigir
):
    # Normaliza params (somente para refletir no template; a listagem é via /api/clients)
    search = (search or "").strip()
    state = (state or "").strip()
    only_customers = _bool(only_customers)
    exclude_mailchimp = _bool(exclude_mailchimp)
    exclude_closed = _bool(exclude_closed)
    exclude_inactive = _bool(exclude_inactive)
    exclude_duplicate = _bool(exclude_duplicate)
    exclude_keywords = _safe_exclude_keywords(search, state, exclude_keywords)

    return templates.TemplateResponse("index.html", {
        "request": request,
        # A lista é carregada no front-end via fetch(/api/clients); aqui só enviamos filtros
        "clients": [],
        "filters": {
            "search": search,
            "state": state,
            "only_customers": only_customers,
            "exclude_mailchimp": exclude_mailchimp,
            "exclude_closed": exclude_closed,
            "exclude_inactive": exclude_inactive,
            "exclude_duplicate": exclude_duplicate,
            "exclude_keywords": exclude_keywords,
        }
    })

@app.get("/client/{client_id}", response_class=HTMLResponse)
async def client_view(request: Request, client_id: int, v: Optional[str] = Query(None)):
    client = db.get_client(client_id)
    if not client:
        raise HTTPException(status_code=404, detail="Client not found")
    try:
        notes = db.list_notes(client_id)
    except Exception:
        notes = []
    return templates.TemplateResponse("client.html", {
        "request": request,
        "client": client,
        "notes": notes
    })

# ---------- API helpers (must NOT be decorated as routes) ----------
def _as_bool(v) -> bool:
    return str(v).lower() in {"1","true","yes","on","y"}

def _as_int(v) -> int:
    return 1 if _as_bool(v) else 0

# ---------- API ----------
@app.get("/api/clients")
def api_clients(
    search: str = "",
    state: str = "",
    only_customers: str = "false",
    exclude_mailchimp: str = "false",
    exclude_closed: str = "false",
    exclude_inactive: str = "false",
    exclude_duplicate: str = "false",
    exclude_keywords: str = "",
    # IMPORTANT: strings here to avoid FastAPI 422 before handler
    limit: str = "1000",
    offset: str = "0",
    v: Optional[str] = Query(None),  # tolera ?v=...
):
    # robustece contra valores malformados (ex.: "5http://...")
    limit_i = _coerce_int(limit, default=1000, minimum=50)
    offset_i = _coerce_int(offset, default=0, minimum=0)

    return db.list_clients(
        search=search.strip(),
        state=state.strip(),
        only_customers=_as_int(only_customers),
        hide_mailchimp=_as_int(exclude_mailchimp),
        hide_closed=_as_int(exclude_closed),
        hide_inactive=_as_int(exclude_inactive),
        hide_duplicate=_as_int(exclude_duplicate),
        exclude_keywords=exclude_keywords.strip(),
        limit=limit_i,
        offset=offset_i,
    )

# ---------- New JSON endpoints ----------
@app.get("/api/client/{client_id}")
def api_client(client_id: int, v: Optional[str] = Query(None)):
    c = db.get_client(client_id)
    if not c:
        raise HTTPException(status_code=404, detail="Client not found")
    return c

@app.get("/api/notes")
def api_notes(client_id: int, v: Optional[str] = Query(None)):
    try:
        return db.list_notes(client_id)
    except Exception:
        return []
