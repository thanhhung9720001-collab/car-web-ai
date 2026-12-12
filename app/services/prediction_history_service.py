from decimal import Decimal

from sqlalchemy.orm import Session

from app.models.prediction_history import PredictionHistory

# Service để lưu lịch sử dự đoán giá xe vào cơ sở dữ liệu.
def save_prediction_history(
    db: Session,
    user_id: int,
    input_data: dict,
    predicted_price_inr: float,
) -> PredictionHistory:
    history = PredictionHistory(
        user_id=user_id,
        input_data=input_data,
        predicted_price_inr=Decimal(str(predicted_price_inr)),
    )

    db.add(history)

    try:
        db.commit()
        db.refresh(history)
    except Exception:
        db.rollback()
        raise

    return history