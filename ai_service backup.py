from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
import os, sqlite3, json
from typing import Optional, List

# Resolve DB path from env or default to local file (same folder as main.py)
DB_PATH = os.getenv("JACKAPP_DB", os.getenv("JACK_DB", "clients.db"))

router = APIRouter(prefix="/ai", tags=["AI"])

# ---------------------------
# DB helpers & bootstrap
# ---------------------------
def _ensure_ai_tables(conn: sqlite3.Connection) -> None:
    """Create AI tables if they don't exist (idempotent & non-destructive)."""
    conn.executescript("""
    CREATE TABLE IF NOT EXISTS ai_results (
      id INTEGER PRIMARY KEY,
      client_id INTEGER NOT NULL,
      model_version TEXT,
      ai_score REAL,
      ai_flags TEXT,
      created_at TEXT DEFAULT (datetime('now')),
      FOREIGN KEY(client_id) REFERENCES clients(id) ON DELETE CASCADE
    );
    CREATE INDEX IF NOT EXISTS idx_ai_results_client_created
      ON ai_results(client_id, created_at);

    CREATE TABLE IF NOT EXISTS note_summaries (
      id INTEGER PRIMARY KEY,
      client_id INTEGER NOT NULL,
      note_count INTEGER DEFAULT 0,
      ai_summary TEXT,
      suggested_next_action TEXT,
      created_at TEXT DEFAULT (datetime('now')),
      FOREIGN KEY(client_id) REFERENCES clients(id) ON DELETE CASCADE
    );
    CREATE INDEX IF NOT EXISTS idx_note_summaries_client_created
      ON note_summaries(client_id, created_at);
    """)
    conn.commit()

def get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    _ensure_ai_tables(conn)
    return conn

def notes_has_text_column(conn: sqlite3.Connection) -> bool:
    cur = conn.cursor()
    cur.execute("PRAGMA table_info(notes)")
    cols = {r["name"].lower() for r in cur.fetchall()}
    return "text" in cols

# ---------------------------
# Models
# ---------------------------
class PreviewReq(BaseModel):
    notes_text: str

class PreviewResp(BaseModel):
    ai_summary: str
    suggested_next_action: str

class ReindexReq(BaseModel):
    client_id: int
    model_version: Optional[str] = "rules-0.1"

class StatusResp(BaseModel):
    client_id: int
    ai_score: Optional[float] = None
    ai_flags: Optional[List[str]] = None
    ai_summary: Optional[str] = None
    suggested_next_action: Optional[str] = None
    note_count: Optional[int] = None
    last_updated: Optional[str] = None

# ---------------------------
# Simple heuristics (placeholder "AI")
# ---------------------------
KEYWORDS_FLAGS = {
    "mailchimp": "mailchimp",
    "closed": "closed",
    "inactive": "inactive",
    "unsubscribe": "unsubscribe",
    "duplicado": "duplicate",
    "duplicate": "duplicate",
    "budget": "budget",
    "preço": "price",
    "preco": "price",
    "price": "price",
    "cotação": "quotation",
    "cotacao": "quotation",
    "quote": "quotation",
    "amostra": "sample",
    "sample": "sample"
}

def infer_flags(text: str) -> List[str]:
    t = text.lower()
    found = set()
    for k, v in KEYWORDS_FLAGS.items():
        if k in t:
            found.add(v)
    return sorted(found)

def score_from_text(text: str) -> float:
    t = text.lower()
    score = 0.5
    for w in ["pedido", "order", "reorder", "cotação", "cotacao", "quote", "price", "preço", "preco", "budget", "follow-up", "call"]:
        if w in t:
            score += 0.05
    for w in ["closed", "inactive", "unsubscribe", "cancel", "no budget", "sem orçamento"]:
        if w in t:
            score -= 0.15
    return max(0.0, min(1.0, score))

def summarize(text: str, limit: int = 280) -> str:
    text = " ".join(text.split())
    return (text[:limit] + "...") if len(text) > limit else text

def next_action_from_text(text: str) -> str:
    t = text.lower()
    if any(k in t for k in ["price", "preço", "preco", "budget", "cotação", "cotacao", "quote"]):
        return "Enviar cotação detalhada e agendar follow-up em 7 dias."
    if any(k in t for k in ["amostra", "sample"]):
        return "Separar/confirmar amostras e enviar tracking."
    if any(k in t for k in ["reorder", "pedido"]):
        return "Confirmar quantidades, prazo e emitir invoice pro-forma."
    if any(k in t for k in ["inactive", "closed", "unsubscribe"]):
        return "Reavaliar interesse em 90 dias; evitar comunicações invasivas."
    return "Agendar follow-up em 14 dias com breve atualização de status."

# ---------------------------
# Endpoints
# ---------------------------
@router.post("/preview", response_model=PreviewResp)
def preview(req: PreviewReq):
    summary = "Resumo automático: " + summarize(req.notes_text)
    action = next_action_from_text(req.notes_text)
    return PreviewResp(ai_summary=summary, suggested_next_action=action)

@router.post("/reindex")
def reindex(req: ReindexReq):
    conn = get_conn()
    cur = conn.cursor()

    # Detect best column (text > content)
    use_text = notes_has_text_column(conn)
    col = "text" if use_text else "content"

    # Collect notes for this client
    cur.execute(f"""
        SELECT COALESCE({col}, '') AS t
        FROM notes
        WHERE client_id = ?
        ORDER BY {('created_at' if col=='text' else 'timestamp')} DESC, id DESC
    """, (req.client_id,))
    rows = cur.fetchall()
    all_text = "\n".join([r["t"] for r in rows]) if rows else ""

    # Compute heuristics
    flags = infer_flags(all_text)
    score = score_from_text(all_text) if all_text else None
    summary = summarize(all_text) if all_text else None
    action = next_action_from_text(all_text) if all_text else None
    note_count = len(rows)

    # Persist snapshots
    cur.execute("""
        INSERT INTO ai_results (client_id, model_version, ai_score, ai_flags)
        VALUES (?, ?, ?, ?)
    """, (req.client_id, req.model_version, score, json.dumps(flags)))

    cur.execute("""
        INSERT INTO note_summaries (client_id, note_count, ai_summary, suggested_next_action)
        VALUES (?, ?, ?, ?)
    """, (req.client_id, note_count, summary, action))

    conn.commit()
    return {"status": "ok", "client_id": req.client_id, "note_count": note_count, "flags": flags, "ai_score": score}

@router.get("/status", response_model=StatusResp)
def status(client_id: int):
    conn = get_conn()
    cur = conn.cursor()

    cur.execute("""
        SELECT ai_score, ai_flags, created_at
        FROM ai_results
        WHERE client_id = ?
        ORDER BY created_at DESC, id DESC
        LIMIT 1
    """, (client_id,))
    r1 = cur.fetchone()

    cur.execute("""
        SELECT note_count, ai_summary, suggested_next_action, created_at
        FROM note_summaries
        WHERE client_id = ?
        ORDER BY created_at DESC, id DESC
        LIMIT 1
    """, (client_id,))
    r2 = cur.fetchone()

    resp = StatusResp(client_id=client_id)
    if r1:
        resp.ai_score = r1["ai_score"]
        try:
            resp.ai_flags = json.loads(r1["ai_flags"]) if r1["ai_flags"] else None
        except Exception:
            resp.ai_flags = None
        resp.last_updated = r1["created_at"]
    if r2:
        resp.note_count = r2["note_count"]
        resp.ai_summary = r2["ai_summary"]
        resp.suggested_next_action = r2["suggested_next_action"]
        resp.last_updated = r2["created_at"] if (not resp.last_updated or r2["created_at"] > resp.last_updated) else resp.last_updated

    return resp
