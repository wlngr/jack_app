from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
import os, sqlite3, json

from typing import Optional, List, Dict

# ===============================
# Config
# ===============================
DB_PATH = os.getenv("JACKAPP_DB", os.getenv("JACK_DB", "clients.db"))

# AI_MODE: "heuristic" (default), "openai", or "ollama"
AI_MODE = os.getenv("AI_MODE", "heuristic").lower().strip()

# Model settings
LLM_MODEL = os.getenv("LLM_MODEL", "gpt-4o-mini")        # for openai; for ollama e.g. "llama3.1:8b-instruct"
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")             # required if AI_MODE=openai
OPENAI_BASE_URL = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1")
# For Ollama (local): default host
OLLAMA_HOST = os.getenv("OLLAMA_HOST", "http://127.0.0.1:11434")

router = APIRouter(prefix="/ai", tags=["AI"])

# ===============================
# DB bootstrap
# ===============================
def _ensure_ai_tables(conn: sqlite3.Connection) -> None:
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

def table_has_col(conn: sqlite3.Connection, table: str, col: str) -> bool:
    cur = conn.cursor()
    cur.execute(f"PRAGMA table_info({table})")
    cols = {r["name"].lower() for r in cur.fetchall()}
    return col.lower() in cols

# ===============================
# Schemas
# ===============================
class PreviewReq(BaseModel):
    notes_text: str

class PreviewResp(BaseModel):
    ai_summary: str
    suggested_next_action: str

class ReindexReq(BaseModel):
    client_id: int
    model_version: Optional[str] = "llm-0.1"

class StatusResp(BaseModel):
    client_id: int
    ai_score: Optional[float] = None
    ai_flags: Optional[List[str]] = None
    ai_summary: Optional[str] = None
    suggested_next_action: Optional[str] = None
    note_count: Optional[int] = None
    last_updated: Optional[str] = None

# ===============================
# Heuristic fallback
# ===============================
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

def heuristic_ai(text: str) -> Dict:
    return {
        "ai_summary": "Resumo automático: " + summarize(text),
        "suggested_next_action": next_action_from_text(text),
        "ai_flags": infer_flags(text),
        "ai_score": score_from_text(text) if text.strip() else None,
    }

# ===============================
# LLM helpers
# ===============================
def call_openai(notes: str) -> Dict:
    """Call OpenAI Chat Completions API (requests; SDK opcional)."""
    import requests

    if not OPENAI_API_KEY:
        raise RuntimeError("OPENAI_API_KEY não definido.")
    url = f"{OPENAI_BASE_URL.rstrip('/')}/chat/completions"
    prompt_system = (
        "Você é um assistente de vendas B2B. Leia notas de relacionamento com o cliente "
        "e devolva um JSON com: ai_summary (até 4 linhas, português), suggested_next_action "
        "(frase curta e acionável), ai_flags (lista de etiquetas curtas) e ai_score (0..1). "
        "Considere sinais de interesse vs. desengajamento. Responda apenas JSON."
    )
    prompt_user = f"Notas do CRM:\n```\n{notes}\n```\nGere o JSON pedido."
    payload = {
        "model": LLM_MODEL,
        "messages": [
            {"role": "system", "content": prompt_system},
            {"role": "user", "content": prompt_user},
        ],
        "temperature": 0.2,
        "response_format": { "type": "json_object" }
    }
    headers = {
        "Authorization": f"Bearer {OPENAI_API_KEY}",
        "Content-Type": "application/json"
    }
    r = requests.post(url, headers=headers, json=payload, timeout=60)
    if not r.ok:
        raise RuntimeError(f"OpenAI HTTP {r.status_code}: {r.text[:200]}")
    data = r.json()
    content = data["choices"][0]["message"]["content"]
    try:
        obj = json.loads(content)
    except Exception:
        # Fallback: wrap as summary only
        obj = {"ai_summary": content.strip(), "suggested_next_action": next_action_from_text(notes)}
    # normalize fields
    return {
        "ai_summary": obj.get("ai_summary") or obj.get("summary") or summarize(notes),
        "suggested_next_action": obj.get("suggested_next_action") or obj.get("next_action") or next_action_from_text(notes),
        "ai_flags": obj.get("ai_flags") or obj.get("flags") or infer_flags(notes),
        "ai_score": float(obj.get("ai_score")) if isinstance(obj.get("ai_score"), (int,float,str)) and str(obj.get("ai_score")).strip() else score_from_text(notes),
    }

def call_ollama(notes: str) -> Dict:
    """Call Ollama local chat API."""
    import requests
    url = f"{OLLAMA_HOST.rstrip('/')}/api/chat"
    prompt_system = (
        "Você é um assistente de vendas B2B. Leia notas de relacionamento com o cliente "
        "e devolva apenas um JSON com: ai_summary, suggested_next_action, ai_flags (lista), ai_score (0..1)."
    )
    prompt_user = f"Notas do CRM:\n```\n{notes}\n```\nResponda somente JSON."
    payload = {
        "model": LLM_MODEL,
        "messages": [
            {"role": "system", "content": prompt_system},
            {"role": "user", "content": prompt_user},
        ],
        "stream": False
    }
    r = requests.post(url, json=payload, timeout=120)
    if not r.ok:
        raise RuntimeError(f"Ollama HTTP {r.status_code}: {r.text[:200]}")
    data = r.json()
    content = data.get("message", {}).get("content", "").strip()
    try:
        obj = json.loads(content)
    except Exception:
        obj = {"ai_summary": content or summarize(notes), "suggested_next_action": next_action_from_text(notes)}
    return {
        "ai_summary": obj.get("ai_summary") or obj.get("summary") or summarize(notes),
        "suggested_next_action": obj.get("suggested_next_action") or obj.get("next_action") or next_action_from_text(notes),
        "ai_flags": obj.get("ai_flags") or obj.get("flags") or infer_flags(notes),
        "ai_score": float(obj.get("ai_score")) if isinstance(obj.get("ai_score"), (int,float,str)) and str(obj.get("ai_score")).strip() else score_from_text(notes),
    }

def run_ai(notes: str) -> Dict:
    """Route to selected AI mode. Falls back to heuristic on error."""
    mode = AI_MODE
    try:
        if mode == "openai":
            return call_openai(notes)
        elif mode == "ollama":
            return call_ollama(notes)
        else:
            return heuristic_ai(notes)
    except Exception as e:
        # Fallback
        return {**heuristic_ai(notes), "_warning": f"AI_MODE={mode} falhou: {e}"}

# ===============================
# Utilities for notes
# ===============================
def get_notes_for_client(conn: sqlite3.Connection, client_id: int) -> List[str]:
    cur = conn.cursor()

    # Decide main text column
    use_text = table_has_col(conn, "notes", "text")
    col = "text" if use_text else "content"

    has_created = table_has_col(conn, "notes", "created_at")
    has_timestamp = table_has_col(conn, "notes", "timestamp")
    if has_created and has_timestamp:
        order_expr = "COALESCE(created_at, timestamp, '')"
    elif has_created:
        order_expr = "created_at"
    elif has_timestamp:
        order_expr = "timestamp"
    else:
        order_expr = "rowid"

    q = f"""
        SELECT COALESCE({col}, '') AS t
        FROM notes
        WHERE client_id = :cid
        ORDER BY {order_expr} DESC, rowid DESC
    """
    cur.execute(q, {"cid": client_id})
    return [r["t"] for r in cur.fetchall()]

# ===============================
# Endpoints
# ===============================
@router.post("/preview", response_model=PreviewResp)
def preview(req: PreviewReq):
    # If using LLM, preview already uses the LLM on raw text provided.
    result = run_ai(req.notes_text or "")
    return PreviewResp(ai_summary=result["ai_summary"], suggested_next_action=result["suggested_next_action"])

@router.post("/reindex")
def reindex(req: ReindexReq):
    conn = get_conn()
    notes_list = get_notes_for_client(conn, req.client_id)
    all_text = "\n".join([n for n in notes_list if n]) if notes_list else ""

    result = run_ai(all_text)

    cur = conn.cursor()
    cur.execute("""
        INSERT INTO ai_results (client_id, model_version, ai_score, ai_flags)
        VALUES (?, ?, ?, ?)
    """, (req.client_id, req.model_version, result.get("ai_score"), json.dumps(result.get("ai_flags", []))))

    cur.execute("""
        INSERT INTO note_summaries (client_id, note_count, ai_summary, suggested_next_action)
        VALUES (?, ?, ?, ?)
    """, (req.client_id, len(notes_list), result.get("ai_summary"), result.get("suggested_next_action")))

    conn.commit()
    return {
        "status": "ok",
        "client_id": req.client_id,
        "note_count": len(notes_list),
        "flags": result.get("ai_flags", []),
        "ai_score": result.get("ai_score"),
        "mode": AI_MODE,
        "model": LLM_MODEL,
        "warning": result.get("_warning")
    }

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
        # pick the newest timestamp
        if (not resp.last_updated) or (r2["created_at"] or "") > (resp.last_updated or ""):
            resp.last_updated = r2["created_at"]

    return resp
