from pathlib import Path

import numpy as np
import pandas as pd
import joblib
import json


MODEL_PATH = (
    Path(__file__).resolve().parents[2]
    / "model_AI"
    / "car_pred_pipeline.joblib"
)

METRICS_PATH = MODEL_PATH.with_name("model_metrics.json")

_model = None

# Hàm để tải thông tin về các chỉ số đánh giá mô hình từ tệp tin JSON
def load_model_metrics() -> dict | None:
    if not METRICS_PATH.is_file():
        return None

    with METRICS_PATH.open(encoding="utf-8") as file:
        return json.load(file)

# Hàm để tải mô hình từ tệp tin joblib
def load_model():
    global _model

    if _model is None:
        _model = joblib.load(MODEL_PATH)

    return _model

# Hàm để kiểm tra xem mô hình đã sẵn sàng hay chưa
def is_model_ready() -> bool:
    return MODEL_PATH.is_file()

# Hàm để dự đoán giá xe dựa trên dữ liệu đầu vào
def predict_price(car_data: dict) -> float:
    model = load_model()
    data = pd.DataFrame([car_data])

    for column in ("engine", "max_power"):
        data[column] = pd.to_numeric(
            data[column]
            .astype("string")
            .str.extract(r"(\d+(?:\.\d+)?)", expand=False),
            errors="coerce",
        ).replace(0, np.nan)

    luxury_brands = [
        "Lexus", "Volvo", "Jaguar", "BMW", "Audi", "Land", "Mercedes-Benz"
    ]

    brand = data["name"].str.split().str[0]
    data["is_luxury"] = brand.isin(luxury_brands).astype(int)
    data["model_name"] = data["name"].str.split().str[:2].str.join(" ")

    data["car_age"] = 2021 - data["year"]
    data["km_per_year"] = np.where(
        data["car_age"] == 0,
        np.nan,
        data["km_driven"] / data["car_age"],
    )
    data["log_km_driven"] = np.log1p(data["km_driven"])

    features = [
        "car_age",
        "log_km_driven",
        "km_per_year",
        "seats",
        "engine",
        "max_power",
        "is_luxury",
        "transmission",
        "fuel",
        "owner",
        "seller_type",
        "model_name",
    ]

    prediction = model.predict(data[features])
    return float(prediction[0])