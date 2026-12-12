from pydantic import BaseModel, Field


class CarPricePredictionInput(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    year: int = Field(ge=1900, le=2100)
    km_driven: int = Field(ge=0)

    fuel: str | None = None
    seller_type: str | None = None
    transmission: str | None = None
    owner: str | None = None
    engine: str | None = None
    max_power: str | None = None
    seats: int | None = Field(default=None, ge=1)