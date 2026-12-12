from sqlalchemy import Column, DateTime, ForeignKey, Identity, Integer, JSON, Numeric, func

from app.models.base import Base



class PredictionHistory(Base):
    __tablename__ = "prediction_history"

    id = Column(Integer, Identity(always=True), primary_key=True)
    user_id = Column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    input_data = Column(JSON, nullable=False)
    predicted_price_inr = Column(Numeric(14, 2), nullable=False)
    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )