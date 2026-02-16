from sqlalchemy import Column, String, Integer, DateTime, Text, Boolean
from database import Base
import datetime
import uuid

class Room(Base):
    __tablename__ = "rooms"
    
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4())[:8])
    created_at = Column(DateTime, default=datetime.datetime.utcnow)
    language = Column(String, default="python")
    code = Column(Text, default="# Напишите свой код здесь")
    is_active = Column(Boolean, default=True)

class CodeRun(Base):
    __tablename__ = "code_runs"
    
    id = Column(Integer, primary_key=True, index=True)
    room_id = Column(String, index=True)
    code = Column(Text)
    language = Column(String)
    output = Column(Text)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)