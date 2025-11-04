
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from database import Base
from models import Client, Note
import csv, os
from datetime import datetime

DB_PATH = "clients.db"

def bootstrap():
    # Remove DB antigo (opcional)
    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)

    engine = create_engine(f"sqlite:///{DB_PATH}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    db = SessionLocal()

    # Carrega CSV de exemplo se existir
    csv_path = "sample_clients.csv"
    if os.path.exists(csv_path):
        with open(csv_path, newline='', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            for row in reader:
                client = Client(
                    c_code=row.get("c_code"),
                    months=int(row["months"]) if row.get("months") else None,
                    customer_name=row.get("customer_name"),
                    last_call=row.get("last_call"),
                    next_call=row.get("next_call"),
                    obs=row.get("obs"),
                    salesman=row.get("salesman"),
                    time_zone=row.get("time_zone"),
                    name_of_contact=row.get("name_of_contact"),
                    phone=row.get("phone"),
                    yearly_volume=row.get("yearly_volume"),
                    email=row.get("email"),
                    city=row.get("city"),
                    state=row.get("state"),
                    country=row.get("country"),
                    status=row.get("status"),
                    loyal=(row.get("loyal") == "1" or row.get("loyal") == "true" or row.get("loyal") == "True")
                )
                db.add(client)
        db.commit()

    # Nota de exemplo
    first = db.query(Client).first()
    if first:
        db.add(Note(client_id=first.id, content="Contato inicial realizado.", created_at=datetime.utcnow()))
        db.commit()

    db.close()
    print("Banco inicializado em:", DB_PATH)

if __name__ == "__main__":
    bootstrap()
