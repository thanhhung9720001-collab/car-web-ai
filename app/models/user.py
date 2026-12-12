from sqlalchemy import Column, DateTime, Identity, Integer, Text, func
from sqlalchemy.orm import declarative_base
from app.models.base import Base

class User(Base):
    __tablename__ = "users"

    id = Column(Integer, Identity(always=True), primary_key=True)
    email = Column(Text, nullable=False, unique=True)
    password_hash = Column(Text, nullable=False)
    # PostgreSQL gán mặc định hai mốc thời gian khi tạo bản ghi.
    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    reset_token_hash = Column(Text, nullable=True)
    reset_token_expires_at = Column(DateTime(timezone=True), nullable=True)