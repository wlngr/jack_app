import sqlite3, json, logging
from datetime import datetime, date
from typing import Optional, Dict
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

try:
    from app.ai_service import compute_client_metrics
except Exception:
    from ai_service import compute_client_metrics

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/ai", tags=["AI"])

def get_conn(db_path: str):
    return sqlite3.connect(db_path, check_same_thread=False)

def _load_client_orders(conn: sqlite3.Connection, client_id: int):
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    cur.execute("SELECT order_date, quantity FROM orders WHERE client_id=? ORDER BY order_date ASC", (client_id,))
    rows = cur.fetchall()
    purchases = []
    for r in rows:
        try:
            d = datetime.strptime(r["order_date"], "%Y-%m-%d").date()
            q = float(r["quantity"]) if r["quantity"] is not None else 0.0
        except Exception:
            continue
        purchases.append({"date": d, "qty": q })
    return purchases

def _is_mailchimp_or_closed(conn: sqlite3.Connection, client_id: int) -> bool:
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    cur.execute("PRAGMA table_info(clients)")
    cols = {row[1].lower() for row in cur.fetchall()}
    candidates = [c for c in ("customer_name","next_call","last_call","obs","code") if c in cols]
    if not candidates:
        return False
    terms = ["%mailchimp%","%closed%"]
    where_parts, params = [], [client_id]
    for c in candidates:
        where_parts.append(f"LOWER(COALESCE({c}, '')) LIKE ? OR LOWER(COALESCE({c}, '')) LIKE ?")
        params += terms
    where = " OR ".join(where_parts)
    sql = f"SELECT 1 FROM clients WHERE id=? AND ({where}) LIMIT 1"
    cur.execute(sql, params)
    return cur.fetchone() is not None

class PreviewOut(BaseModel):
    client_id: int
    today: str
    metrics: Optional[Dict] = None
    flags: Optional[Dict] = None
    excluded: bool = False

@router.get("/ttb/preview", response_model=PreviewOut)
def ttb_preview(client_id: int, db_path: str = Query(...), exclude_mailchimp_closed: bool = True):
    try:
        conn = get_conn(db_path)
        if exclude_mailchimp_closed and _is_mailchimp_or_closed(conn, client_id):
            return PreviewOut(client_id=client_id, today=str(date.today()), excluded=True, flags={"excluded":"mailchimp_or_closed"})
        purchases = _load_client_orders(conn, client_id)
        m = compute_client_metrics(purchases)
        if "score" in m:
            return PreviewOut(client_id=client_id, today=str(date.today()), metrics=m)
        return PreviewOut(client_id=client_id, today=str(date.today()), flags=m.get("flags", {}))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"TTB preview failed: {e}")
    finally:
        try: conn.close()
        except Exception: pass

@router.post("/ttb/reindex")
def ttb_reindex(client_id: Optional[int] = None, db_path: str = Query(...), exclude_mailchimp_closed: bool = True):
    try:
        conn = get_conn(db_path); conn.row_factory = sqlite3.Row
        cur = conn.cursor()
        if client_id is not None:
            ids = [client_id]
        else:
            cur.execute("SELECT id FROM clients"); ids = [r["id"] for r in cur.fetchall()]
        updated = 0
        for cid in ids:
            try:
                if exclude_mailchimp_closed and _is_mailchimp_or_closed(conn, cid):
                    cur.execute(
                        "UPDATE clients SET ai_time_to_buy_date=?, ai_time_to_buy_score=NULL, ai_virtual_inventory=NULL, ai_reorder_point=NULL, ai_flags=? WHERE id=?",
                        (str(date.today()), json.dumps({"excluded":"mailchimp_or_closed"}), cid)
                    )
                    continue
                purchases = _load_client_orders(conn, cid)
                m = compute_client_metrics(purchases)
                if "score" in m:
                    cur.execute(
                        "UPDATE clients SET ai_time_to_buy_date=?, ai_time_to_buy_score=?, ai_virtual_inventory=?, ai_reorder_point=?, ai_flags=? WHERE id=?",
                        (str(date.today()), m["score"], m["virtual_inventory"], m["reorder_point"], json.dumps(m.get("flags", {})), cid)
                    ); updated += 1
                else:
                    cur.execute(
                        "UPDATE clients SET ai_time_to_buy_date=?, ai_time_to_buy_score=NULL, ai_virtual_inventory=NULL, ai_reorder_point=NULL, ai_flags=? WHERE id=?",
                        (str(date.today()), json.dumps(m.get("flags", {"low_history": True})), cid)
                    )
            except Exception:
                continue
        conn.commit()
        return {"updated": updated, "total_processed": len(ids)}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"TTB reindex failed: {e}")
    finally:
        try: conn.close()
        except Exception: pass
