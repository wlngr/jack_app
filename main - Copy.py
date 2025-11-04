import os
import sqlite3
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional

from fastapi import FastAPI, Request, HTTPException, Query
from fastapi.responses import JSONResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

# ------------------------------------------------------------------------------
# Config: caminhos de templates e estáticos
# ------------------------------------------------------------------------------
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
TEMPLATES_DIR = os.path.join(BASE_DIR, "templates")
STATIC_DIR = os.path.join(BASE_DIR, "static")

app = FastAPI(title="Jack App")

# monta /static
if os.path.isdir(STATIC_DIR):
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

# Templates Jinja na pasta /templates (confirmado na sua estrutura)
templates = Jinja2Templates(directory=TEMPLATES_DIR)

DB_PATH = os.path.join(BASE_DIR, "clients.db")


# ------------------------------------------------------------------------------
# Helpers de DB
# ------------------------------------------------------------------------------
def get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def table_exists(conn: sqlite3.Connection, table: str) -> bool:
    cur = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND LOWER(name)=LOWER(?)",
        (table,)
    )
    return cur.fetchone() is not None


def ensure_notes_created_at(conn: sqlite3.Connection) -> None:
    """
    Garante que a coluna created_at exista em notes.
    Sem DEFAULTs dinâmicos para evitar o erro "non-constant default".
    """
    cur = conn.execute("PRAGMA table_info(notes)")
    cols = [r["name"] for r in cur.fetchall()]
    if "created_at" not in cols:
        conn.execute("ALTER TABLE notes ADD COLUMN created_at TEXT")
        conn.commit()
        print("[DB MIGRATION] Column 'created_at' added to 'notes'.")
    else:
        print("[DB MIGRATION] Column 'created_at' already exists.")


def ensure_minimal_schema(conn: sqlite3.Connection) -> None:
    """
    Faz checagens leves sem alterar sua estrutura de filtros.
    - Garante tabela notes mínima.
    - Garante coluna created_at nas notes.
    """
    # garantir tabela notes (caso ela exista, este CREATE IF NOT EXISTS não altera nada)
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS notes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            client_id INTEGER NOT NULL,
            content TEXT NOT NULL
            -- created_at será garantida logo abaixo
        )
        """
    )
    conn.commit()
    ensure_notes_created_at(conn)


def detect_clients_table(conn: sqlite3.Connection) -> str:
    """
    Seu DB estável usa 'clients' (snake_case).
    Ainda assim verificamos para logar de forma amigável.
    """
    cur = conn.execute("SELECT name FROM sqlite_master WHERE type='table'")
    names = sorted([r["name"] for r in cur.fetchall()])
    print("[DB] Tables found:", names)
    # preferimos 'clients' se existir
    if "clients" in names:
        print("[DB] Using table: clients")
        return "clients"
    # fallback: se houver 'Clients'
    if "Clients" in names:
        print("[DB] Using table: Clients")
        return "Clients"
    # por padrão, retornamos 'clients'
    print("[DB] Using table (fallback): clients")
    return "clients"


def get_clients_columns(conn: sqlite3.Connection, table: str) -> List[str]:
    cur = conn.execute(f'PRAGMA table_info("{table}")')
    cols = [r["name"] for r in cur.fetchall()]
    print(f"[DB] Columns in {table}:", cols)
    return cols


# ------------------------------------------------------------------------------
# Startup: log leve e garantia mínima das notes
# ------------------------------------------------------------------------------
@app.on_event("startup")
def on_startup():
    try:
        conn = get_conn()
        ensure_minimal_schema(conn)
        table = detect_clients_table(conn)
        get_clients_columns(conn, table)
        conn.close()
    except Exception as e:
        print("[DB] Startup check failed:", e)


# ------------------------------------------------------------------------------
# Mapeamento de colunas (snake_case) -> chaves com nomes do seu JSON estável
# ------------------------------------------------------------------------------
# Seu JSON original expõe chaves com espaços e maiúsculas (compatível com seu front já existente)
FIELD_MAP = [
    ("id", "id"),
    ("code", "C. Code"),
    ("customer_name", "Customer Name"),
    ("city", "City"),
    ("state", "State"),
    ("last_call", "Last Call"),
    ("next_call", "Next Call"),
    ("salesman", "Salesman"),
    ("phone", "Phone"),
    ("email", "Email"),
    ("is_customer", "Is Customer"),
]


def row_to_item(row: sqlite3.Row) -> Dict[str, Any]:
    item = {}
    for db_key, out_key in FIELD_MAP:
        item[out_key] = row[db_key] if db_key in row.keys() else None
    # Campos opcionais que às vezes aparecem em seus dumps; mantemos nulos
    for extra in ["country", "Time Zone", "Yearly Volume", "obs", "Status", "Loyal", "Name of Contact"]:
        if extra not in item:
            item[extra] = None
    return item


def is_text_flag(value: Optional[str]) -> bool:
    """
    Verifica se Next Call é um texto de status (Mailchimp, Closed, NO etc.)
    """
    if value is None:
        return False
    v = str(value).strip().lower()
    return v in {"mailchimp", "mailchimp.", "mail chimp", "closed", "no", "n/a"} or "closed" in v or "mailchimp" in v


def parse_dt_maybe(s: Optional[str]) -> Optional[datetime]:
    if not s:
        return None
    s = str(s).strip()
    if is_text_flag(s):
        return None
    # Tenta alguns formatos comuns que já vi aparecerem nos seus dados
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M", "%Y-%m-%d", "%Y-%m-%dT%H:%M:%S"):
        try:
            return datetime.strptime(s, fmt)
        except ValueError:
            continue
    # Não conseguiu interpretar como data/hora válida
    return None


# ------------------------------------------------------------------------------
# Páginas HTML (usa templates existentes)
# ------------------------------------------------------------------------------
@app.get("/", response_class=HTMLResponse)
def home(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})


@app.get("/client/{client_id}", response_class=HTMLResponse)
def client_page(client_id: int, request: Request):
    return templates.TemplateResponse("client.html", {"request": request, "client_id": client_id})


@app.get("/callplanner", response_class=HTMLResponse)
def callplanner_page(request: Request):
    return templates.TemplateResponse("callplanner.html", {"request": request})


# ------------------------------------------------------------------------------
# API: Lista de clientes com filtros (mantido como no backup)
# ------------------------------------------------------------------------------
@app.get("/api/clients")
def api_clients(
    q: Optional[str] = Query(default=None),
    state: Optional[str] = Query(default=None),
    only_customers: Optional[bool] = Query(default=False),
    exclude_mailchimp: Optional[bool] = Query(default=False),
    exclude_closed: Optional[bool] = Query(default=False),
    exclude_inactive: Optional[bool] = Query(default=False),   # mantido por compatibilidade (não altera sua SQL antiga)
    exclude_duplicate: Optional[bool] = Query(default=False),  # idem
):
    conn = get_conn()
    table = detect_clients_table(conn)

    # Base SQL com colunas snake_case do DB
    sql = f"""
        SELECT
            id, code, customer_name, city, state,
            last_call, next_call, salesman, phone, email, is_customer
        FROM "{table}"
        WHERE 1=1
    """
    params: List[Any] = []

    # Busca textual por nome
    if q is not None and str(q).strip() != "":
        sql += " AND LOWER(customer_name) LIKE ?"
        params.append(f"%{q.strip().lower()}%")

    # Filtro por estado (igualdade)
    if state is not None and str(state).strip() != "":
        sql += " AND UPPER(state) = ?"
        params.append(state.strip().upper())

    # Apenas clientes (is_customer = 1)
    if only_customers:
        sql += " AND (is_customer = 1)"

    # Excluir Mailchimp (valor textual em next_call)
    if exclude_mailchimp:
        sql += " AND (LOWER(next_call) NOT LIKE '%mailchimp%')"

    # Excluir Closed
    if exclude_closed:
        sql += " AND (LOWER(next_call) NOT LIKE '%closed%')"

    # exclude_inactive / exclude_duplicate mantidos por compatibilidade com seu front.
    # (Não alteramos a lógica SQL aqui para não impactar seu backup estável.)

    sql += " ORDER BY customer_name COLLATE NOCASE ASC"

    cur = conn.cursor()
    cur.execute(sql, params)
    rows = cur.fetchall()
    conn.close()

    items = [row_to_item(r) for r in rows]
    print(f"[API] Loaded {len(items)} clients (filters: q={q}, state={state})")
    return {"count": len(items), "items": items}


# ------------------------------------------------------------------------------
# API: Cliente por id
# ------------------------------------------------------------------------------
@app.get("/api/client/{client_id}")
def api_client(client_id: int):
    conn = get_conn()
    table = detect_clients_table(conn)
    cur = conn.cursor()
    cur.execute(
        f"""
        SELECT
            id, code, customer_name, city, state,
            last_call, next_call, salesman, phone, email, is_customer
        FROM "{table}"
        WHERE id=?
        """,
        (client_id,),
    )
    row = cur.fetchone()
    conn.close()
    if not row:
        raise HTTPException(status_code=404, detail="Client not found")
    return row_to_item(row)


# ------------------------------------------------------------------------------
# API: Notas (histórico)
# ------------------------------------------------------------------------------
@app.get("/api/notes")
def list_notes(client_id: int = Query(...)):
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        """
        SELECT id, client_id, content, created_at
        FROM notes
        WHERE client_id = ?
        ORDER BY id DESC
        """,
        (client_id,),
    )
    rows = cur.fetchall()
    conn.close()

    def cast(r: sqlite3.Row) -> Dict[str, Any]:
        return {
            "id": r["id"],
            "client_id": r["client_id"],
            "content": r["content"],
            "created_at": r["created_at"],
        }

    return {"count": len(rows), "items": [cast(r) for r in rows]}


@app.post("/api/notes")
def add_note(client_id: int = Query(...), content: str = Query(...)):
    if not content or not str(content).strip():
        raise HTTPException(status_code=400, detail="Empty note content.")

    conn = get_conn()
    cur = conn.cursor()
    created_at = datetime.now().isoformat(timespec="seconds")
    cur.execute(
        "INSERT INTO notes (client_id, content, created_at) VALUES (?, ?, ?)",
        (client_id, content.strip(), created_at),
    )
    conn.commit()
    note_id = cur.lastrowid
    conn.close()
    return {"ok": True, "id": note_id, "created_at": created_at}


# ------------------------------------------------------------------------------
# API: Atualiza datas (Last Call / Next Call) no client (snake_case!)
# ------------------------------------------------------------------------------
@app.post("/api/update_call_dates")
def update_call_dates(
    client_id: int = Query(...),
    last_call: Optional[str] = Query(None),
    next_call: Optional[str] = Query(None),
):
    # Gravamos exatamente nas colunas snake_case do DB
    conn = get_conn()
    cur = conn.cursor()

    # Prepara valores (aceita None ou string)
    last_call_v = last_call.strip() if last_call else None
    next_call_v = next_call.strip() if next_call else None

    cur.execute(
        'UPDATE clients SET last_call = ?, next_call = ? WHERE id = ?',
        (last_call_v, next_call_v, client_id)
    )
    conn.commit()
    conn.close()
    return {"ok": True}


# ------------------------------------------------------------------------------
# API: Call Planner (somente com Next Call preenchido como data)
# ------------------------------------------------------------------------------
@app.get("/api/callplanner")
def api_callplanner(
    days_soon: int = Query(3, ge=1, le=30)  # janela para "due soon"
):
    """
    Retorna somente clientes com Next Call interpretável como data/hora.
    Classificação:
      - overdue:   next_call < hoje
      - due_soon:  hoje <= next_call <= hoje + days_soon
      - on_time:   next_call > hoje + days_soon
    Entradas 'Mailchimp', 'Closed', 'NO' etc. são ignoradas aqui.
    """
    conn = get_conn()
    table = detect_clients_table(conn)
    cur = conn.cursor()
    cur.execute(
        f"""
        SELECT id, code, customer_name, city, state,
               last_call, next_call, salesman, phone, email, is_customer
        FROM "{table}"
        WHERE next_call IS NOT NULL AND TRIM(next_call) <> ''
        """
    )
    rows = cur.fetchall()
    conn.close()

    today = datetime.now()
    soon_limit = today + timedelta(days=days_soon)

    def classify(next_call_str: Optional[str]) -> Optional[str]:
        dt = parse_dt_maybe(next_call_str)
        if not dt:
            return None
        if dt.date() < today.date():
            return "overdue"
        if today.date() <= dt.date() <= soon_limit.date():
            return "due_soon"
        return "on_time"

    items = []
    for r in rows:
        next_call_val = r["next_call"]
        if is_text_flag(next_call_val):
            # ignoramos no planner
            continue
        status = classify(next_call_val)
        if not status:
            # não é data válida -> ignora
            continue
        item = row_to_item(r)
        item["planner_status"] = status
        items.append(item)

    # Ordena por próxima ligação (data)
    def dt_key(it: Dict[str, Any]):
        return parse_dt_maybe(it.get("Next Call")) or datetime.max

    items.sort(key=dt_key)

    return {"count": len(items), "items": items}


# ------------------------------------------------------------------------------
# Healthcheck simples (opcional)
# ------------------------------------------------------------------------------
@app.get("/health")
def health():
    ok = os.path.exists(DB_PATH)
    return {"ok": ok, "db_path": DB_PATH}
