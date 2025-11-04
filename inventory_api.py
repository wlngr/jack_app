# inventory_api.py — drop-in router for products, purchases and inventory predictions
# Usage in main.py:
#   from inventory_api import router as inventory_router
#   app.include_router(inventory_router, prefix="/api")
#
# Env var DB_PATH supported; default: "app.db" (adjust to your path).

import os, io, csv, sqlite3
from datetime import datetime, date, timedelta
from fastapi import APIRouter, UploadFile, File, HTTPException, Query
from typing import Optional, List, Dict, Any

DB_PATH = os.getenv("DB_PATH", "app.db")

router = APIRouter(tags=["inventory"])

def connect():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def ensure_schema(conn):
    conn.executescript(\"\"\"
    PRAGMA foreign_keys=ON;
    CREATE TABLE IF NOT EXISTS products (
      id INTEGER PRIMARY KEY,
      code TEXT UNIQUE NOT NULL,
      name TEXT,
      description TEXT NOT NULL,
      unit TEXT DEFAULT 'pcs'
    );
    CREATE TABLE IF NOT EXISTS purchases (
      id INTEGER PRIMARY KEY,
      client_id INTEGER NOT NULL,
      product_id INTEGER NOT NULL,
      qty REAL NOT NULL,
      purchased_at TEXT NOT NULL,
      price_total REAL,
      doc_ref TEXT,
      FOREIGN KEY(product_id) REFERENCES products(id)
    );
    CREATE INDEX IF NOT EXISTS idx_purchases_client_product_date
      ON purchases(client_id, product_id, purchased_at);
    CREATE TABLE IF NOT EXISTS client_product_settings (
      client_id INTEGER NOT NULL,
      product_id INTEGER NOT NULL,
      lead_time_days INTEGER DEFAULT 7,
      safety_stock REAL DEFAULT 0,
      default_pack REAL,
      PRIMARY KEY (client_id, product_id),
      FOREIGN KEY(product_id) REFERENCES products(id)
    );
    \"\"\")
    conn.commit()

def parse_dt(s: str) -> datetime:
    if not s: return None
    s = str(s).strip().replace(\" \", \"T\")
    try:
        return datetime.fromisoformat(s)
    except Exception:
        # try YYYY-MM-DD only
        try:
            return datetime.strptime(s[:10], \"%Y-%m-%d\")
        except Exception:
            return None

def pad2(n:int)->str: return str(n).zfill(2)

def format_date_only(dt: datetime) -> Optional[str]:
    if not dt: return None
    return f\"{dt.year}-{pad2(dt.month)}-{pad2(dt.day)}\"

def estimate_usage(purchases: List[sqlite3.Row]) -> float:
    # average per day on last 90 days (or last up to 3 purchases)
    if not purchases: return 0.0
    now = datetime.now()
    cutoff = now - timedelta(days=90)
    window = [p for p in purchases if parse_dt(p[\"purchased_at\"]) and parse_dt(p[\"purchased_at\"]) >= cutoff]
    if not window:
        window = purchases[-3:]
    if len(window) == 1:
        d = (now - parse_dt(window[0][\"purchased_at\"])).days or 1
        return max(float(window[0][\"qty\"]) / d, 0.0)
    first = parse_dt(window[0][\"purchased_at\"]) or now
    last  = parse_dt(window[-1][\"purchased_at\"]) or now
    span = (last - first).days or 1
    total = sum(float(p[\"qty\"]) for p in window)
    return max(total / span, 0.0)

def compute_prediction(rows: List[sqlite3.Row], lead_time_days:int=7, safety_stock:float=0.0) -> Dict[str, Any]:
    if not rows:
        return {\"usage_per_day\": 0.0, \"on_hand\": None, \"runout_date\": None, \"rop\": safety_stock}
    rows = sorted(rows, key=lambda r: parse_dt(r[\"purchased_at\"]) or datetime.min)
    U = estimate_usage(rows)
    last = rows[-1]
    last_dt = parse_dt(last[\"purchased_at\"]) or datetime.now()
    last_qty = float(last[\"qty\"])
    if U <= 0:
        return {\"usage_per_day\": 0.0, \"on_hand\": None, \"runout_date\": None, \"rop\": safety_stock}
    days_since = (datetime.now() - last_dt).days
    on_hand = max(last_qty - U*days_since, 0.0)
    rop = U*lead_time_days + safety_stock
    runout_date = (last_dt + timedelta(days=(last_qty / U))).date()
    return {
        \"usage_per_day\": round(U, 2),
        \"on_hand\": round(on_hand, 1),
        \"runout_date\": str(runout_date),
        \"rop\": round(rop, 1),
        \"last_purchase\": format_date_only(last_dt),
        \"last_qty\": last_qty
    }

@router.on_event(\"startup\")
def _startup():
    with connect() as conn:
        ensure_schema(conn)

@router.get(\"/products\")
def list_products(q: Optional[str]=None, limit:int=200):
    with connect() as conn:
        sql = \"SELECT id, code, COALESCE(name, description) AS name, description, unit FROM products\"
        params = []
        if q:
            sql += \" WHERE code LIKE ? OR description LIKE ?\"
            params += [f\"%{q}%\", f\"%{q}%\"]
        sql += \" ORDER BY code LIMIT ?\"
        params.append(limit)
        cur = conn.execute(sql, params)
        return {\"items\": [dict(row) for row in cur.fetchall()]}

@router.post(\"/products/import\")
async def import_products(file: UploadFile = File(...)):
    content = await file.read()
    text = content.decode(\"utf-8\", errors=\"ignore\")
    rdr = csv.DictReader(io.StringIO(text))
    n = 0
    with connect() as conn:
        ensure_schema(conn)
        for row in rdr:
            code = (row.get(\"code\") or row.get(\"Code\") or '').strip()
            if not code: continue
            desc = (row.get(\"description\") or row.get(\"Description\") or '').strip()
            name = row.get(\"name\") or None
            unit = (row.get(\"unit\") or 'pcs').strip()
            conn.execute(\"INSERT OR IGNORE INTO products(code, name, description, unit) VALUES(?,?,?,?)\",
                         (code, name, desc, unit))
            n += 1
        conn.commit()
    return {\"imported\": n}

@router.post(\"/purchases\")
def add_purchase(client_id:int, code:str, qty:float, purchased_at:str, doc_ref: Optional[str]=None):
    dt = parse_dt(purchased_at)
    if not dt:
        raise HTTPException(400, \"Invalid purchased_at date format.\")
    with connect() as conn:
        ensure_schema(conn)
        cur = conn.execute(\"SELECT id FROM products WHERE code=?\", (code,))
        r = cur.fetchone()
        if not r:
            raise HTTPException(400, f\"Unknown product code: {code}\")
        pid = r[\"id\"]
        conn.execute(\"INSERT INTO purchases(client_id, product_id, qty, purchased_at, doc_ref) VALUES(?,?,?,?,?)\",
                     (client_id, pid, qty, purchased_at, doc_ref))
        conn.commit()
    return {\"ok\": True}

@router.post(\"/purchases/import\")
async def import_purchases(file: UploadFile = File(...)):
    content = await file.read()
    text = content.decode(\"utf-8\", errors=\"ignore\")
    rdr = csv.DictReader(io.StringIO(text))
    n = 0
    with connect() as conn:
        ensure_schema(conn)
        for row in rdr:
            code = (row.get(\"code\") or '').strip()
            if not code: continue
            cur = conn.execute(\"SELECT id FROM products WHERE code=?\", (code,))
            prod = cur.fetchone()
            if not prod:
                # auto-insert minimal product if missing
                conn.execute(\"INSERT OR IGNORE INTO products(code, description) VALUES(?, ?)\", (code, row.get(\"description\") or code))
                prod = conn.execute(\"SELECT id FROM products WHERE code=?\", (code,)).fetchone()
            pid = prod[\"id\"]
            client_id = int(row.get(\"client_id\") or 0)
            qty = float(row.get(\"qty\") or 0)
            purchased_at = row.get(\"purchased_at\") or row.get(\"date\") or ''
            if not client_id or qty <= 0 or not purchased_at: continue
            conn.execute(\"INSERT INTO purchases(client_id, product_id, qty, purchased_at, doc_ref) VALUES(?,?,?,?,?)\",
                         (client_id, pid, qty, purchased_at, row.get(\"doc_ref\")))
            n += 1
        conn.commit()
    return {\"imported\": n}

@router.get(\"/purchases\")
def list_purchases(client_id: Optional[int]=None, code: Optional[str]=None, days:int=180, limit:int=500):
    since = (datetime.now() - timedelta(days=days)).strftime(\"%Y-%m-%d\")
    with connect() as conn:
        sql = (\"SELECT p.id, p.client_id, pr.code, pr.description, p.qty, p.purchased_at, p.doc_ref \"
               \"FROM purchases p JOIN products pr ON pr.id=p.product_id WHERE date(p.purchased_at)>=date(?)\")
        params = [since]
        if client_id:
            sql += \" AND p.client_id=?\"; params.append(client_id)
        if code:
            sql += \" AND pr.code=?\"; params.append(code)
        sql += \" ORDER BY p.purchased_at DESC LIMIT ?\"; params.append(limit)
        rows = [dict(r) for r in conn.execute(sql, params)]
        return {\"items\": rows, \"since\": since}

@router.get(\"/inventory/predictions\")
def inventory_predictions(days:int=60, buffer:int=7, client_id: Optional[int]=None, code: Optional[str]=None, limit:int=200):
    # Returns predicted runout for clients/products within next N days
    with connect() as conn:
        ensure_schema(conn)
        base_sql = (\"SELECT p.client_id, pr.id AS product_id, pr.code, pr.description, p.qty, p.purchased_at \"
                    \"FROM purchases p JOIN products pr ON pr.id=p.product_id\")
        where = []
        params = []
        if client_id: where.append(\"p.client_id=?\"); params.append(client_id)
        if code: where.append(\"pr.code=?\"); params.append(code)
        if where: base_sql += \" WHERE \" + \" AND \".join(where)
        base_sql += \" ORDER BY p.client_id, pr.id, p.purchased_at ASC\"
        rows = [dict(r) for r in conn.execute(base_sql, params)]
        # group
        groups = {}
        for r in rows:
            key = (r[\"client_id\"], r[\"product_id\"]) if \"product_id\" in r else (r[\"client_id\"], r.get(\"id\"))
            groups.setdefault(key, []).append(r)
        out = []
        today = date.today()
        for (cid, pid), lst in groups.items():
            pred = compute_prediction(lst)
            runout = pred.get(\"runout_date\")
            if not runout:
                continue
            run_dt = datetime.strptime(runout, \"%Y-%m-%d\").date()
            days_to = (run_dt - today).days
            if days_to <= days:
                status = \"upcoming\"
                if days_to <= 0:
                    status = \"overdue\"
                elif days_to <= buffer:
                    status = \"today\"
                item = {
                    \"client_id\": cid,
                    \"product_id\": pid,
                    \"code\": lst[-1][\"code\"],
                    \"description\": lst[-1][\"description\"],
                    \"usage_per_day\": pred[\"usage_per_day\"],
                    \"on_hand\": pred[\"on_hand\"],
                    \"runout_date\": runout,
                    \"days_to_runout\": days_to,
                    \"status\": status,
                    \"last_purchase\": pred.get(\"last_purchase\"),
                    \"last_qty\": pred.get(\"last_qty\"),
                }
                out.append(item)
        out.sort(key=lambda x: x[\"days_to_runout\"])  # soonest first
        return {\"count\": len(out), \"items\": out[:limit]}