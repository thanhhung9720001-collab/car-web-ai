from datetime import date
from typing import Literal

from pydantic import BaseModel

class AssistantQuestion(BaseModel):
    question: str
    conversation_id: int | None = None
    start_date: date | None = None
    end_date: date | None = None
    granularity: Literal["day", "month"] = "month"
