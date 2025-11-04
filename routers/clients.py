# app/routers/clients.py
import sqlite3, json
from fastapi import APIRouter, Query, HTTPException
from typing import List, Dict, Any

router = APIRouter(prefix="/clients", tags=["Clients"])

def get_conn(db_path: str):
    # check_same_thread=False porque o Uvicorn roda com reload/threads
    return sqlite3.connect(db_path, check_same_thread=False)

def _parse_flags(val):
    if val is None: 
        return {}
    if isinstance(val, (dict, list)): 
        return val
    if isinstance(val, str):
        t = val.strip().lower()
        if t in ("", "none", "null"): 
            return {}
        try:
            return json.loads(val)
        except Exception:
            return {}
    return {}

@router.get("")
def list_clients(
    db_path: str = Query("./clients.db"),
    only_customers: bool = Query(False),
    exclude_mailchimp: bool = Query(False),
    exclude_closed: bool = Query(False),
) -> Dict[str, Any]:
    """
    Retorna {"count": N, "items": [...]}
    Inclui os campos AI: ai_time_to_buy_date/score/virtual_inventory/reorder_point/ai_flags
    """
    try:
        con = get_conn(db_path)
        con.row_factory = sqlite3.Row
        cur = con.cursor()

        where = []
        params: List[Any] = []

        if only_customers:
            where.append("COALESCE(is_customer, 0) = 1")

        if exclude_mailchimp:
            where.append("LOWER(COALESCE(customer_name, '')) NOT LIKE '%mailchimp%'")

        if exclude_closed:
            where.append("LOWER(COALESCE(customer_name, '')) NOT LIKE '%closed%'")

        sql = """
        SELECT
            id,
            code,
            customer_name,
            city,
            state,
            phone,
            email,
            COALESCE(is_customer, 0) AS is_customer,
            ai_time_to_buy_date,
            ai_time_to_buy_score,
            ai_virtual_inventory,
            ai_reorder_point,
            ai_flags
        FROM clients
        """
        if where:
            sql += " WHERE " + " AND ".join(where)

        # Dica: para ordenar por quem tem score primeiro:
        # sql += " ORDER BY (ai_time_to_buy_score IS NOT NULL) DESC, ai_time_to_buy_score DESC, id ASC"
        sql += " ORDER BY id ASC"

        cur.execute(sql, params)
        rows = [dict(r) for r in cur.fetchall()]

        # normaliza flags para objeto
        for r in rows:
            r["ai_flags"] = _parse_flags(r.get("ai_flags"))
            # compat: se seu front olhar "Customer Name", expõe também:
            if "customer_name" in r and "Customer Name" not in r:
                r["Customer Name"] = r["customer_name"]
            if "id" in r and "ID" not in r:
                r["ID"] = r["id"]

        return {"count": len(rows), "items": rows}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"/api/clients failed: {e}")
    finally:
        try:
            con.close()
        except Exception:
            pass
