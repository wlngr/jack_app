# import_csv_to_new_db.py
# Uso: python import_csv_to_new_db.py caminho\arquivo.csv [saida.db]
# Cria um novo DB (padrão: clients_fixed.db) e popula a tabela clients com mapeamento inteligente de colunas.
import csv, sqlite3, sys, os, re
from datetime import datetime

def sniff_delimiter(path):
    with open(path, 'r', encoding='utf-8', errors='ignore') as f:
        sample = f.read(4096)
    for d in [';', ',', '\t', '|']:
        if sample.count(d) > 5:
            return d
    return ','

def norm(s):
    return re.sub(r'\s+', ' ', (s or '').strip())

def parse_date(s):
    s = (s or '').strip()
    if not s or s.lower() in ['next call','last call','n/a','na','none','null','-','--']:
        return ''
    fmts = ['%Y-%m-%d','%d/%m/%Y','%m/%d/%Y','%d-%m-%Y','%m-%d-%Y']
    for fmt in fmts:
        try:
            dt = datetime.strptime(s, fmt)
            return dt.strftime('%Y-%m-%d')
        except ValueError:
            pass
    try:
        dt = datetime.strptime(s, '%Y-%m')
        return dt.strftime('%Y-%m-01')
    except:
        return s

EXPECTED = [
    "Customer Name","Name of Contact","City","State","Phone","Email",
    "Yearly Volume","Last Call","Next Call","Salesman","obs"
]

SYNONYMS = {
    "Customer Name": ["customer name","customer","client","cliente","company","company name","account name","business","store name","razao social","razão social","nome","nome do cliente"],
    "Name of Contact": ["name of contact","contact","contact name","contato","responsavel","responsável","poc","buyer"],
    "City": ["city","cidade","municipio","município","town"],
    "State": ["state","estado","uf","province","provincia","província"],
    "Phone": ["phone","telefone","tel","cell","mobile","celular","whatsapp"],
    "Email": ["email","e-mail","mail"],
    "Yearly Volume": ["yearly volume","volume","annual volume","faturamento","volume anual","gmv"],
    "Last Call": ["last call","ultima ligacao","última ligação","last_contact","last call date"],
    "Next Call": ["next call","proxima ligacao","próxima ligação","next_contact","next call date","follow up","follow-up"],
    "Salesman": ["salesman","vendedor","rep","representante","sdr","account manager","am","owner"],
    "obs": ["obs","observacoes","observações","notes","note","comentarios","comentários","descricao","descrição","remarks"]
}

def map_headers(header):
    low = [h.lower().strip() for h in header]
    mapping = {}
    for exp in EXPECTED:
        if exp in header:
            mapping[exp] = exp
            continue
        found = None
        for syn in SYNONYMS.get(exp, []):
            for i, h in enumerate(low):
                if h == syn:
                    found = header[i]
                    break
            if found: break
        mapping[exp] = found
    return mapping

def main():
    if len(sys.argv) < 2:
        print("Uso: python import_csv_to_new_db.py caminho\arquivo.csv [saida.db]")
        sys.exit(1)
    csv_path = sys.argv[1]
    out_db = sys.argv[2] if len(sys.argv) >=3 else "clients_fixed.db"

    if not os.path.exists(csv_path):
        print("Arquivo CSV não encontrado:", csv_path); sys.exit(1)

    delim = sniff_delimiter(csv_path)
    print("Delimitador detectado:", repr(delim))

    with open(csv_path, 'r', encoding='utf-8', errors='ignore', newline='') as f:
        reader = csv.DictReader(f, delimiter=delim)
        header = reader.fieldnames
        print("Colunas CSV:", header)
        mapping = map_headers(header)
        print("Mapeamento:", mapping)

        con = sqlite3.connect(out_db)
        cur = con.cursor()
        cur.execute('''CREATE TABLE IF NOT EXISTS clients (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            "Customer Name" TEXT,
            "Name of Contact" TEXT,
            "City" TEXT,
            "State" TEXT,
            "Phone" TEXT,
            "Email" TEXT,
            "Yearly Volume" TEXT,
            "Last Call" TEXT,
            "Next Call" TEXT,
            "Salesman" TEXT,
            "obs" TEXT
        )''')

        ins = '''INSERT INTO clients ("Customer Name","Name of Contact","City","State","Phone","Email","Yearly Volume","Last Call","Next Call","Salesman","obs")
                 VALUES (?,?,?,?,?,?,?,?,?,?,?)'''
        n=0
        for row in reader:
            vals = {}
            for exp in EXPECTED:
                col = mapping.get(exp)
                val = row.get(col, '') if col else ''
                if exp in ["Customer Name","Name of Contact","City","State","Phone","Email","Salesman","obs","Yearly Volume"]:
                    vals[exp] = norm(val)
                elif exp in ["Last Call","Next Call"]:
                    vals[exp] = parse_date(val)
            tup = [vals.get(k, '') for k in EXPECTED]
            cur.execute(ins, tup)
            n+=1
        con.commit()
        con.close()
        print(f"OK: {n} linhas importadas para {out_db}")

if __name__ == "__main__":
    main()
