from sqlalchemy import Column, Integer, String
from app.database.database import Base

class Client(Base):
    __tablename__ = "clients"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String)
    email = Column(String)
    state = Column(String)