from datetime import date
from decimal import Decimal

from pydantic import BaseModel, Field


class SaleInput(BaseModel):
    customer_id: int = Field(gt=0)
    car_id: int = Field(gt=0)
    sold_on: date
    sale_price: Decimal = Field(gt=0)
    cost_price: Decimal = Field(ge=0)
    direct_cost: Decimal = Field(default=Decimal("0"), ge=0)
