from sqlalchemy import Column, Date, DateTime, Integer, Numeric, Text, func
from sqlalchemy.orm import relationship
from app.models.base import Base


class Car(Base):
    __tablename__ = "cars"

    id = Column(Integer, primary_key=True)
    name = Column(Text)
    year = Column(Integer)
    selling_price = Column(Integer)
    km_driven = Column(Integer)
    fuel = Column(Text)
    seller_type = Column(Text)
    transmission = Column(Text)
    owner = Column(Text)
    mileage = Column(Text)
    engine = Column(Text)
    max_power = Column(Text)
    torque = Column(Text)
    seats = Column(Integer)
    stocked_on = Column(Date, nullable=True)
    purchase_price = Column(Numeric, nullable=True)
    listed_on = Column(Date, nullable=True)
    asking_price = Column(Numeric, nullable=True)
    stock_status = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())

    sale = relationship("Sale", back_populates="car", uselist=False)
