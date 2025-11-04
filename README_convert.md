
# Conversor de banco legado → clients.db compatível

Este script converte um banco SQLite *legado* (com colunas como `C. Code`, `Customer Name` etc.) para o esquema usado pelo app:

- Tabela `clients` com **id INTEGER PRIMARY KEY AUTOINCREMENT**
- Colunas em snake_case compatíveis com o app
- Criação da tabela `notes` (se não existir)

## Uso

1) Faça BACKUP do seu banco antigo (ex.: `legacy_clients.db`).
2) Coloque o arquivo `.db` na mesma pasta deste script.
3) Rode:
```
python convert_legacy_db.py legacy_clients.db clients.db
```
- O primeiro argumento é o caminho do banco **legado**.
- O segundo é o caminho de saída (geralmente `clients.db` na pasta do app).

4) Abra o app:
```
uvicorn main:app --reload
```

## Mapeamento de colunas

- `C. Code` → `c_code`
- `months` → `months`
- `Customer Name` → `customer_name`
- `Last Call` → `last_call`
- `Next Call` → `next_call`
- `obs` → `obs`
- `Salesman` → `salesman`
- `Time Zone` → `time_zone`
- `Name of Contact` → `name_of_contact`
- `Phone` → `phone`
- `Yearly Volume` → `yearly_volume`
- `Email` → `email`
- `City` → `city`
- `State` → `state`
- `country` → `country`
- `Status` (se existir) → `status`
- `loyal` (se existir) → `loyal` (0/1). Se não existir, assume 0.

Se algum campo tiver nome diferente, o script tenta detectar por aproximação básica.
