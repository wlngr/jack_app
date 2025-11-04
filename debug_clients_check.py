# debug_clients_check.py
# Coloque este arquivo na MESMA pasta do clients.db e rode:  python debug_clients_check.py
import sqlite3, os, sys

DB = os.path.abspath("./clients.db")
print("DB path:", DB)
if not os.path.exists(DB):
    print("ERRO: clients.db não encontrado nesta pasta.")
    sys.exit(1)

con = sqlite3.connect(DB)
cur = con.cursor()

def q1(sql, params=()):
    row = cur.execute(sql, params).fetchone()
    return row[0] if row else None

try:
    total = q1('SELECT COUNT(*) FROM clients')
    closed = q1('SELECT COUNT(*) FROM clients WHERE LOWER("Customer Name") LIKE "%closed%"')
    mailchimp = q1('SELECT COUNT(*) FROM clients WHERE LOWER("Customer Name") LIKE "%mailchimp%"')
    header = q1('SELECT COUNT(*) FROM clients WHERE LOWER("Customer Name") = "customer name"')
    with_next_call = q1('SELECT COUNT(*) FROM clients WHERE TRIM(COALESCE("Next Call","")) <> ""')

    print(f"Total de clientes: {total}")
    print(f"Com 'closed' no nome: {closed}")
    print(f"Com 'mailchimp' no nome: {mailchimp}")
    print(f"Possível linha-cabeçalho (Customer Name == 'Customer Name'): {header}")
    print(f"Com 'Next Call' preenchido: {with_next_call}")

    # Amostra de 5 clientes conforme a tela /index (sem filtros)
    sample = cur.execute('SELECT id, "Customer Name", "City", "State", "Next Call" FROM clients ORDER BY LOWER("Customer Name") ASC LIMIT 5').fetchall()
    print("\nAmostra (5):")
    for r in sample:
        print(r)

except sqlite3.OperationalError as e:
    print("Erro de SQL:", e)
    print("Dica: verifique se a tabela se chama 'clients' e se as colunas existem com esses nomes exatos.")
finally:
    con.close()

print("\nSe 'Total de clientes' > 0 mas a tela não mostra nada:")
print("- Desmarque os filtros 'Ocultar Mailchimp' e 'Ocultar Closed' na /index")
print("- Confira se o arquivo clients.db está na mesma pasta que o main.py")
print("- No Call Planner, ajuste a data 'Início' e 'Janela (dias)' para alcançar os registros de 'Next Call'")
