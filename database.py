from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base
from pathlib import Path
import os

def _build_sqlite_url(path_str: str) -> str:
    """Return a portable SQLAlchemy SQLite URL for an absolute file path."""
    p = Path(path_str).expanduser().resolve()
    # Use POSIX form to avoid backslash escaping issues in URLs
    return f"sqlite:///{p.as_posix()}"

# Point JACKAPP_DB to your real DB file (e.g., C:\\path\\to\\clients.db).
DB_PATH = os.getenv("JACKAPP_DB", "clients.db")
SQLALCHEMY_DATABASE_URL = _build_sqlite_url(DB_PATH)

# Simple debug print so you can confirm which file is being used
print(f"[database] Using SQLite file: {Path(DB_PATH).expanduser().resolve()}")

engine = create_engine(
    SQLALCHEMY_DATABASE_URL,
    connect_args={"check_same_thread": False}
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
