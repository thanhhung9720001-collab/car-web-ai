from pydantic import BaseModel, Field
from datetime import date
from decimal import Decimal
from typing import Literal



class CarCreate(BaseModel):
    name: str = Field(min_length=1)
    year: int = Field(gt=0)
    selling_price: int = Field(gt=0)
    km_driven: int = Field(ge=0)
    fuel: str | None = None
    seller_type: str | None = None
    transmission: str | None = None
    owner: str | None = None
    mileage: str | None = None
    engine: str | None = None
    max_power: str | None = None
    torque: str | None = None
    seats: int | None = Field(default=None, ge=1)

class CarStockUpdate(BaseModel):
    stocked_on: date | None = None
    purchase_price: Decimal | None = Field(default=None, ge=0)
    listed_on: date | None = None
    asking_price: Decimal | None = Field(default=None, ge=0)
    stock_status: Literal["available", "reserved"] | None = None


class InventoryCarCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    year: int = Field(gt=0)
    km_driven: int = Field(ge=0)
    selling_price: int | None = Field(default=None, ge=0)
    fuel: str | None = None
    seller_type: str | None = None
    transmission: str | None = None
    owner: str | None = None
    mileage: str | None = None
    engine: str | None = None
    max_power: str | None = None
    torque: str | None = None
    seats: int | None = Field(default=None, ge=1)
    stocked_on: date
    purchase_price: Decimal = Field(ge=0)
    listed_on: date | None = None
    asking_price: Decimal = Field(ge=0)
    stock_status: Literal["available"] = "available"
