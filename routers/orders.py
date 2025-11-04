# routers/orders.py
import sqlite3
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel
from typing import List, Optional
from datetime import datetime

router = APIRouter(prefix="/orders", tags=["Orders"])

def get_conn(db_path: str):
    return sqlite3.connect(db_path, check_same_thread=False)

class OrderIn(BaseModel):
    client_id: int
    product_code: str
    product_name: Optional[str] = None
    order_date: str   # YYYY-MM-DD
    quantity: float

class OrderOut(OrderIn):
    id: int

def validate_date_str(d: str):
    try:
        datetime.strptime(d, "%Y-%m-%d")
    except ValueError:
        raise HTTPException(status_code=400, detail="order_date must be YYYY-MM-DD")


@router.get("", response_model=List[OrderOut])
def list_orders(
    client_id: Optional[int] = Query(default=None),
    db_path: str = Query(..., description="Path to SQLite DB, e.g. ./clients.db")
):
    conn = get_conn(db_path)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    if client_id is None:
        cur.execute("SELECT * FROM orders ORDER BY order_date DESC, id DESC")
    else:
        cur.execute("SELECT * FROM orders WHERE client_id=? ORDER BY order_date DESC, id DESC", (client_id,))
    rows = cur.fetchall()
    conn.close()
    return [OrderOut(**dict(r)) for r in rows]


@router.post("", response_model=OrderOut, status_code=201)
def create_order(order: OrderIn, db_path: str = Query(...)):
    validate_date_str(order.order_date)
    conn = get_conn(db_path)
    cur = conn.cursor()
    # Ensure client exists
    cur.execute("SELECT id FROM clients WHERE id=?", (order.client_id,))
    if cur.fetchone() is None:
        conn.close()
        raise HTTPException(status_code=404, detail="client_id not found in clients")
    cur.execute(
        """        INSERT INTO orders (client_id, product_code, product_name, order_date, quantity)
        VALUES (?, ?, ?, ?, ?)
        """,        (order.client_id, order.product_code, order.product_name, order.order_date, order.quantity)
    )
    new_id = cur.lastrowid
    conn.commit()
    conn.close()
    return OrderOut(id=new_id, **order.dict())


@router.put("/{order_id}", response_model=OrderOut)
def update_order(order_id: int, order: OrderIn, db_path: str = Query(...)):
    validate_date_str(order.order_date)
    conn = get_conn(db_path)
    cur = conn.cursor()
    cur.execute("SELECT id FROM orders WHERE id=?", (order_id,))
    if cur.fetchone() is None:
        conn.close()
        raise HTTPException(status_code=404, detail="Order not found")
    cur.execute(
        """        UPDATE orders
        SET client_id=?, product_code=?, product_name=?, order_date=?, quantity=?
        WHERE id=?
        """,        (order.client_id, order.product_code, order.product_name, order.order_date, order.quantity, order_id)
    )
    conn.commit()
    conn.close()
    return OrderOut(id=order_id, **order.dict())


@router.delete("/{order_id}", status_code=204)
def delete_order(order_id: int, db_path: str = Query(...)):
    conn = get_conn(db_path)
    cur = conn.cursor()
    cur.execute("DELETE FROM orders WHERE id=?", (order_id,))
    if cur.rowcount == 0:
        conn.close()
        raise HTTPException(status_code=404, detail="Order not found")
    conn.commit()
    conn.close()
    return None
