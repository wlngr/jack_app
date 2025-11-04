# app/call_planner.py
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from typing import Optional, List, Literal
import sqlite3, datetime

try:
    from db import get_db
except Exception:
    DB_PATH = "clients.db"
    def get_db():
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        return conn

router = APIRouter()

Priority = Literal["low","normal","high"]
Status = Literal["scheduled","done","skipped","canceled"]
Recurrence = Literal["none","daily","weekly","monthly","quarterly","yearly"]
OutcomeType = Literal["completed","no_answer","rescheduled","voicemail","skipped","canceled"]

class CallPlanIn(BaseModel):
    client_id: int = Field(..., description="clients.id")
    title: str
    notes: Optional[str] = None
    priority: Priority = "normal"
    status: Status = "scheduled"
    due_at: datetime.datetime
    duration_minutes: int = 15
    recurrence: Recurrence = "none"
    tz: str = "America/New_York"

class CallPlanOut(CallPlanIn):
    id: int
    created_at: str
    updated_at: str

class OutcomeIn(BaseModel):
    outcome: OutcomeType
    outcome_notes: Optional[str] = None

def _row(r: sqlite3.Row): return {k: r[k] for k in r.keys()}

def _next_due_at(current: datetime.datetime, recurrence: str):
    if recurrence == "none": return None
    if recurrence == "daily": return current + datetime.timedelta(days=1)
    if recurrence == "weekly": return current + datetime.timedelta(weeks=1)
    if recurrence == "monthly": return current + datetime.timedelta(days=30)
    if recurrence == "quarterly": return current + datetime.timedelta(days=91)
    if recurrence == "yearly":
        try: return current.replace(year=current.year + 1)
        except ValueError: return current.replace(month=2, day=28, year=current.year + 1)
    return None

@router.get("/", response_model=List[CallPlanOut])
def list_call_plans(
    status: Optional[Status] = Query(None),
    priority: Optional[Priority] = Query(None),
    client_id: Optional[int] = Query(None),
    from_dt: Optional[str] = Query(None),
    to_dt: Optional[str] = Query(None),
    db: sqlite3.Connection = Depends(get_db),
):
    q = "SELECT * FROM call_plans WHERE 1=1"; p = []
    if status: q += " AND status=?"; p.append(status)
    if priority: q += " AND priority=?"; p.append(priority)
    if client_id: q += " AND client_id=?"; p.append(client_id)
    if from_dt: q += " AND due_at>=?"; p.append(from_dt)
    if to_dt: q += " AND due_at<=?"; p.append(to_dt)
    q += " ORDER BY due_at ASC"
    rows = db.execute(q, p).fetchall()
    return [_row(r) for r in rows]

@router.get("/{plan_id}", response_model=CallPlanOut)
def get_call_plan(plan_id: int, db: sqlite3.Connection = Depends(get_db)):
    r = db.execute("SELECT * FROM call_plans WHERE id=?", (plan_id,)).fetchone()
    if not r: raise HTTPException(404, "Call plan not found")
    return _row(r)

@router.post("/", response_model=CallPlanOut)
def create_call_plan(payload: CallPlanIn, db: sqlite3.Connection = Depends(get_db)):
    db.execute(
        "INSERT INTO call_plans (client_id,title,notes,priority,status,due_at,duration_minutes,recurrence,tz) VALUES (?,?,?,?,?,?,?,?,?)",
        (payload.client_id, payload.title, payload.notes, payload.priority, payload.status,
         payload.due_at.isoformat(), payload.duration_minutes, payload.recurrence, payload.tz),
    )
    new_id = db.execute("SELECT last_insert_rowid() AS id").fetchone()["id"]
    r = db.execute("SELECT * FROM call_plans WHERE id=?", (new_id,)).fetchone()
    return _row(r)

@router.put("/{plan_id}", response_model=CallPlanOut)
def update_call_plan(plan_id: int, payload: CallPlanIn, db: sqlite3.Connection = Depends(get_db)):
    cur = db.execute(
        "UPDATE call_plans SET client_id=?,title=?,notes=?,priority=?,status=?,due_at=?,duration_minutes=?,recurrence=?,tz=? WHERE id=?",
        (payload.client_id, payload.title, payload.notes, payload.priority, payload.status,
         payload.due_at.isoformat(), payload.duration_minutes, payload.recurrence, payload.tz, plan_id),
    )
    if cur.rowcount == 0: raise HTTPException(404, "Call plan not found")
    r = db.execute("SELECT * FROM call_plans WHERE id=?", (plan_id,)).fetchone()
    return _row(r)

@router.delete("/{plan_id}")
def delete_call_plan(plan_id: int, db: sqlite3.Connection = Depends(get_db)):
    cur = db.execute("DELETE FROM call_plans WHERE id=?", (plan_id,))
    if cur.rowcount == 0: raise HTTPException(404, "Call plan not found")
    return {"ok": True, "deleted_id": plan_id}

@router.post("/{plan_id}/outcomes")
def add_outcome(plan_id: int, payload: OutcomeIn, db: sqlite3.Connection = Depends(get_db)):
    r = db.execute("SELECT * FROM call_plans WHERE id=?", (plan_id,)).fetchone()
    if not r: raise HTTPException(404, "Call plan not found")
    db.execute("INSERT INTO call_outcomes (call_plan_id,outcome,outcome_notes) VALUES (?,?,?)",
               (plan_id, payload.outcome, payload.outcome_notes))
    if payload.outcome == "completed":
        db.execute("UPDATE call_plans SET status='done' WHERE id=?", (plan_id,))
        if r["recurrence"] and r["recurrence"] != "none":
            try: current = datetime.datetime.fromisoformat(r["due_at"])
            except Exception: current = datetime.datetime.utcnow()
            next_dt = _next_due_at(current, r["recurrence"])
            if next_dt:
                db.execute("INSERT INTO call_plans (client_id,title,notes,priority,status,due_at,duration_minutes,recurrence,tz) VALUES (?,?,?,?,?,?,?,?,?)",
                           (r["client_id"], r["title"], r["notes"], r["priority"], "scheduled",
                            next_dt.isoformat(), r["duration_minutes"], r["recurrence"], r["tz"]))
    return {"ok": True}

@router.post("/{plan_id}/status/{new_status}")
def set_status(plan_id: int, new_status: Status, db: sqlite3.Connection = Depends(get_db)):
    cur = db.execute("UPDATE call_plans SET status=? WHERE id=?", (new_status, plan_id))
    if cur.rowcount == 0: raise HTTPException(404, "Call plan not found")
    return {"ok": True, "id": plan_id, "status": new_status}