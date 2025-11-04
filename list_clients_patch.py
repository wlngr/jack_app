
# list_clients (patch) — cole dentro do seu db.py substituindo a função existente.
# - Converte flags true/false em 0/1
# - Aplica filtros: only_customers, exclude_mailchimp, exclude_closed, exclude_inactive, state, search, exclude_keywords
# - Paginação: limit, offset
# - Retorno: {"count": <total>, "items": [ {...}, ... ]}

import os, sqlite3

def list_clients(
    search: str = "",
    state: str = "",
    only_customers: int = 0,
    hide_mailchimp: int = 0,
    hide_closed: int = 0,
    hide_inactive: int = 0,
    hide_duplicate: int = 0,   # (opcional; não aplicado em SQL nesta versão)
    exclude_keywords: str = "",
    limit: int = 1000,
    offset: int = 0,
):
    DB_PATH = os.environ.get("DB_PATH", os.path.abspath(os.path.join(os.path.dirname(__file__), "clients.db")))
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    cur = con.cursor()

    # Resolve nomes de colunas reais no banco (pois podem variar)
    cur.execute('PRAGMA table_info(clients)')
    cols = [r[1] for r in cur.fetchall()]
    low = {c.lower(): c for c in cols}
    def col(*cands, default=None):
        for c in cands:
            cc = low.get(c.lower())
            if cc:
                return cc
        return default

    col_id      = col('id', 'ID')
    col_code    = col('C. Code', 'C Code', 'Customer Code', 'Code')
    col_cust    = col('Customer Name', 'Company Name', 'Company', 'Customer', 'Client', 'Name')
    col_contact = col('Name of Contact', 'Contact Name', 'Contact')
    col_city    = col('City')
    col_state   = col('State', 'ST')
    col_email   = col('Email', 'E-mail')
    col_phone   = col('Phone', 'Telephone', 'Tel')
    col_sales   = col('Salesman', 'Sales Rep', 'Salesperson', 'Rep')
    col_last    = col('Last Call', 'LastCall', 'last_call')
    col_next    = col('Next Call', 'NextCall', 'next_call')

    where = []
    params = []

    # Filtro por estado (case-insensitive)
    if state and col_state:
        where.append(f'LOWER("{col_state}") = LOWER(?)')
        params.append(state.strip())

    # only_customers => exige C. Code não vazio
    if only_customers and col_code:
        where.append(f'TRIM(COALESCE("{col_code}", "")) <> ""')

    # Excluir status por Next Call (começa com)
    if hide_mailchimp and col_next:
        where.append(f'UPPER(COALESCE("{col_next}", "")) NOT LIKE "MAILCHIMP%%"')
    if hide_closed and col_next:
        where.append(f'UPPER(COALESCE("{col_next}", "")) NOT LIKE "CLOSED%%"')
    if hide_inactive and col_next:
        where.append(f'UPPER(COALESCE("{col_next}", "")) NOT LIKE "INACTIVE%%"')

    # Busca textual ampla
    if search:
        like = f'%{search.strip()}%'
        text_cols = [c for c in [col_code, col_cust, col_email, col_phone, col_city, col_state, col_sales, col_contact] if c]
        if text_cols:
            blocks = [f'("{c}" LIKE ?)' for c in text_cols]
            where.append('(' + ' OR '.join(blocks) + ')')
            params.extend([like] * len(text_cols))

    # Palavras/chaves a excluir (separadas por vírgula)
    if exclude_keywords:
        tokens = [t.strip() for t in exclude_keywords.split(',') if t.strip()]
        text_cols = [c for c in [col_code, col_cust, col_email, col_phone, col_city, col_state, col_sales, col_contact] if c]
        for t in tokens:
            like = f'%{t}%'
            if text_cols:
                blocks = [f'("{c}" NOT LIKE ?)' for c in text_cols]
                where.append('(' + ' AND '.join(blocks) + ')')
                params.extend([like] * len(text_cols))

    where_sql = (" WHERE " + " AND ".join(where)) if where else ""

    # Total antes da paginação
    cur.execute(f'SELECT COUNT(*) AS cnt FROM clients{where_sql}', params)
    total = cur.fetchone()["cnt"]

    # Dados paginados
    order_sql = f' ORDER BY "{col_id}" DESC' if col_id else ''
    cur.execute(f'SELECT * FROM clients{where_sql}{order_sql} LIMIT ? OFFSET ?', params + [int(limit), int(offset)])
    rows = [dict(r) for r in cur.fetchall()]

    con.close()
    return {"count": total, "items": rows}
