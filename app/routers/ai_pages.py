from pathlib import Path

from fastapi import APIRouter, Request, Depends
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from jwt.exceptions import InvalidTokenError
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.core.security import decode_token
from app.schemas.prediction import CarPricePredictionInput
from app.services.ai_service import is_model_ready, predict_price, load_model_metrics
from app.services.currency_service import inr_to_vnd
from app.db.session import get_db
from app.models.user import User
from app.services.prediction_history_service import save_prediction_history


router = APIRouter()
templates = Jinja2Templates(
    directory=Path(__file__).resolve().parents[2] / "templates"
)

# Đăng ký route để hiển thị trang dự đoán giá xe.
@router.get("/ai", response_class=HTMLResponse)
def ai_page(request: Request):
    token = request.cookies.get("access_token")

    if not token:
        return RedirectResponse(url="/login", status_code=303)

    try:
        decode_token(token)
    except InvalidTokenError:
        return RedirectResponse(url="/login", status_code=303)

    return templates.TemplateResponse(
        request=request,
        name="ai.html",
        context={
            "request": request,
            "model_ready": is_model_ready(),
            "model_metrics": load_model_metrics(),
        },
    )

# Đăng ký route để xử lý dự đoán giá xe từ dữ liệu đầu vào.
@router.post("/ai/predict", response_class=HTMLResponse)
async def predict_car_price(request: Request, db: Session = Depends(get_db)):
    token = request.cookies.get("access_token")

    if not token:
        return RedirectResponse(url="/login", status_code=303)

    try:
        token_data = decode_token(token)
        user_id = int(token_data["sub"])
    except (InvalidTokenError, KeyError, ValueError):
        return RedirectResponse(url="/login", status_code=303)

    metrics = load_model_metrics()
    
    if db.get(User, user_id) is None:
        return RedirectResponse(url="/login", status_code=303)
    form_data = dict(await request.form())

    # Chuyển các trường dữ liệu rỗng thành None để tránh lỗi khi validate.
    for field in (
        "fuel",
        "seller_type",
        "transmission",
        "owner",
        "engine",
        "max_power",
        "seats",
    ):
        if form_data.get(field) == "":
            form_data[field] = None

    try:
        car = CarPricePredictionInput.model_validate(form_data)
    except ValidationError as error:
        return templates.TemplateResponse(
            request=request,
            name="ai.html",
            context={"error": str(error), "form_data": form_data, "model_metrics": metrics},
            status_code=422,
        )

    if not is_model_ready():
        return templates.TemplateResponse(
            request=request,
            name="ai.html",
            context={
                "error": "Không tìm thấy file model dự đoán. Hãy kiểm tra model_AI/car_pred_pipeline.joblib rồi khởi động lại ứng dụng.",
                "model_metrics": metrics,
            },
            status_code=503,
        )
    
    input_data = car.model_dump()
    price_inr = predict_price(car.model_dump())

    save_prediction_history(
        db=db,
        user_id=user_id,
        input_data=input_data,
        predicted_price_inr=price_inr,
    )

    price_vnd = inr_to_vnd(price_inr)

    return templates.TemplateResponse(
        request=request,
        name="ai.html",
        context={
            "prediction_inr": price_inr,
            "prediction_vnd": price_vnd,
            "form_data": form_data,
            "model_metrics": metrics,
        },
    )
