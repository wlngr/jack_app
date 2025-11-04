
from sqlalchemy import Column, Integer, String, Text, Boolean, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from datetime import datetime
from database import Base

class Client(Base):
    __tablename__ = "clients"
    id = Column(Integer, primary_key=True, index=True)
    c_code = Column(String, index=True)            # "C. Code"
    months = Column(Integer, nullable=True)        # média de meses
    customer_name = Column(String, index=True)
    last_call = Column(String, nullable=True)
    next_call = Column(String, nullable=True)
    obs = Column(Text, nullable=True)
    salesman = Column(String, nullable=True)
    time_zone = Column(String, nullable=True)
    name_of_contact = Column(String, nullable=True)
    phone = Column(String, nullable=True)
    yearly_volume = Column(String, nullable=True)
    email = Column(String, nullable=True)
    city = Column(String, nullable=True)
    state = Column(String, nullable=True)
    country = Column(String, nullable=True)
    status = Column(String, nullable=True)         # "Closed", "Mailchimp", "Inactive" etc.
    loyal = Column(Boolean, default=False)

    notes = relationship("Note", back_populates="client", cascade="all, delete-orphan")

class Note(Base):
    __tablename__ = "notes"
    id = Column(Integer, primary_key=True, index=True)
    client_id = Column(Integer, ForeignKey("clients.id"), index=True)
    content = Column(Text, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow)

    client = relationship("Client", back_populates="notes")
