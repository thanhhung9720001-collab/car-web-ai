from pydantic import BaseModel, EmailStr, Field, ConfigDict


class UserCreate(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)

class UserRead(BaseModel):
    # Pydantic đọc trực tiếp id và email từ đối tượng User của SQLAlchemy.
    model_config = ConfigDict(from_attributes=True)
    id: int
    email: EmailStr