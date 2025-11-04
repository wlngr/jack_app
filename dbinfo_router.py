from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import text
from database import get_db
import os

router = APIRouter()

@router.get("/dbinfo")
def dbinfo(db: Session = Depends(get_db)):
    rows = db.execute(text("PRAGMA database_list;")).fetchall()
    path = rows[0][2] if rows else "desconhecido"
    try:
        total = db.execute(text("SELECT COUNT(*) FROM clients")).scalar()
    except Exception as e:
        total = f"erro: {e}"
    return {
        "JACKAPP_DB_env": os.getenv("JACKAPP_DB"),
        "sqlite_path": path,
        "clients_count": total
    }
