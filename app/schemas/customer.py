from pydantic import BaseModel, EmailStr, Field, field_validator


class CustomerInput(BaseModel):
    full_name: str = Field(min_length=2, max_length=200)
    phone: str = Field(min_length=8, max_length=30)
    email: EmailStr | None = Field(default=None, max_length=254)
    province: str | None = Field(default=None, max_length=120)
    occupation: str | None = Field(default=None, max_length=120)
    monthly_income_range: str | None = Field(default=None, max_length=80)

    @field_validator("full_name")
    @classmethod
    def normalize_full_name(cls, value: str) -> str:
        value = " ".join(value.split())
        if len(value) < 2:
            raise ValueError("Họ và tên cần ít nhất 2 ký tự.")
        return value

    @field_validator("phone")
    @classmethod
    def normalize_phone(cls, value: str) -> str:
        value = value.strip()
        if len(value) < 8:
            raise ValueError("Số điện thoại cần ít nhất 8 ký tự.")
        return value

    @field_validator("email", "province", "occupation", "monthly_income_range", mode="before")
    @classmethod
    def normalize_optional_text(cls, value):
        if value is None:
            return None
        if isinstance(value, str):
            value = value.strip()
            return value or None
        return value
