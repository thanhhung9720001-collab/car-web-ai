from sqlalchemy import Column, Date, DateTime, ForeignKey, Identity, Integer, Numeric, func
from sqlalchemy.orm import relationship

from app.models.base import Base


class Sale(Base):
    __tablename__ = "sales"

    id = Column(Integer, Identity(always=True), primary_key=True)
    customer_id = Column(Integer, ForeignKey("customers.id", ondelete="RESTRICT"), nullable=False)
    car_id = Column(Integer, ForeignKey("cars.id", ondelete="RESTRICT"), nullable=False, unique=True)
    sold_on = Column(Date, nullable=False)
    sale_price = Column(Numeric(14, 2), nullable=False)
    # Existing PostgreSQL column name; UI/service use the clearer cost_price.
    cost_price = Column("purchase_cost", Numeric(14, 2), nullable=False)
    direct_cost = Column(Numeric(14, 2), nullable=False, server_default="0")
    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())

    customer = relationship("Customer", back_populates="sales")
    car = relationship("Car", back_populates="sale")
