from sqlalchemy import Column, DateTime, Identity, Integer, Text, func
from sqlalchemy.orm import relationship

from app.models.base import Base


class Customer(Base):
    __tablename__ = "customers"

    id = Column(Integer, Identity(always=True), primary_key=True)
    full_name = Column(Text, nullable=False)
    phone = Column(Text, nullable=False)
    email = Column(Text, nullable=True)
    # The existing PostgreSQL schema names this field `city`.
    province = Column("city", Text, nullable=True)
    occupation = Column(Text, nullable=True)
    # Keep the descriptive Python name while mapping to the existing DB column.
    monthly_income_range = Column("income_band", Text, nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())

    sales = relationship("Sale", back_populates="customer")
