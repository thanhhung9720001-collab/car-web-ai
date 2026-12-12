import json
from pathlib import Path
from sklearn.model_selection import train_test_split
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import OneHotEncoder
from xgboost import XGBRegressor

import pandas as pd
import numpy as np
import joblib

# Đọc dữ liệu từ file CSV
project_dir = Path(__file__).resolve().parents[2]
data_path = ( project_dir
    / "ITA202-HocMayCoBan"
    / "ASM_PS47270"
    / "data"
    / "Car details v3.csv"
)

data = pd.read_csv(data_path)

print(data.shape)
print(data.head())

# Bỏ trùng lặp
print("Số dòng trước khi bỏ trùng:", len(data))
print("Số dòng trùng:", data.duplicated().sum())

data = data.drop_duplicates().reset_index(drop=True)

print("Số dòng sau khi bỏ trùng:", len(data))

# Xử lý dữ liệu: tách số từ engine và max_power
for col in ["engine", "max_power"]:
    data[col] = (
        data[col]
        .str.extract(r"(\d+(?:\.\d+)?)", expand=False)
        .astype(float)
        # Xem giá trị 0 như dữ liệu thiếu để Pipeline điền trung vị.
        .replace(0, np.nan)
    )

# Tạo thêm đặc trưng is_luxury dựa trên thương hiệu xe. Nếu thương hiệu thuộc nhóm xe sang thì is_luxury = 1, ngược lại = 0.
luxury_brands = [
    "Lexus", "Volvo", "Jaguar", "BMW", "Audi", "Land", "Mercedes-Benz"
]

brand = data["name"].str.split().str[0]
data["is_luxury"] = brand.isin(luxury_brands).astype(int)

# Lấy hai từ đầu làm nhóm dòng xe. Ví dụ Maruti Swift Dzire VDI thành Maruti Swift.
data["model_name"] = data["name"].str.split().str[:2].str.join(" ")

# Tính tuổi xe, số km trung bình mỗi năm và log của km_driven.
data["car_age"] = 2021 - data["year"]
data["km_per_year"] = data["km_driven"] / data["car_age"]
# log1p nén các giá trị km lớn và vẫn dùng được cho xe chạy 0 km.
data["log_km_driven"] = np.log1p(data["km_driven"])

# Chia train và test
# X là thông tin về xe, y là giá bán cần dự đoán
X = data.drop(columns=["selling_price"])
y = data["selling_price"]

X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.2, random_state=42
)

print("Train:", X_train.shape, y_train.shape)
print("Test: ", X_test.shape, y_test.shape)

# Chọn cột số và cột phân loại cho Pipeline.
numeric_features = [
    "car_age",
    "log_km_driven",
    "km_per_year",
    "seats",
    "engine",
    "max_power",
    "is_luxury",
]

categorical_features = [
    "transmission", "fuel", "owner", "seller_type", "model_name"
]
features = numeric_features + categorical_features

# Pipeline học median và các nhóm One-Hot từ tập train.
# XGBoost dùng cây quyết định nên không cần StandardScaler.
preprocessor = ColumnTransformer([
    ("numeric", SimpleImputer(strategy="median"), numeric_features),
    ("categorical", OneHotEncoder(handle_unknown="ignore"), categorical_features),
], sparse_threshold=0)

# Đọc siêu tham số XGBoost từ file JSON nằm cùng thư mục.
params_path = Path(__file__).resolve().with_name("model_params.json")
with params_path.open(encoding="utf-8") as file:
    model_params = json.load(file)

pipeline = Pipeline([
    ("preprocessor", preprocessor),
    ("model", XGBRegressor(**model_params)),
])

# Huấn luyện và dự đoán trực tiếp theo giá gốc.
pipeline.fit(X_train[features], y_train)
y_pred = pipeline.predict(X_test[features])

# So sánh giá dự đoán với giá thực tế trên tập test.
r2 = r2_score(y_test, y_pred)
mae = mean_absolute_error(y_test, y_pred)
rmse = np.sqrt(mean_squared_error(y_test, y_pred))

print(f"R²   = {r2:.3f}")
print(f"MAE  = {mae:,.2f}")
print(f"RMSE = {rmse:,.2f}")

# Tạo thư mục model bên trong thư mục FastAPI rồi lưu Pipeline
model_dir = Path(__file__).resolve().parent / "model_AI"
model_dir.mkdir(exist_ok=True)

# Lưu các chỉ số đánh giá mô hình vào file JSON để hiển thị trên trang web.
metrics = {
    "r2": float(r2),
    "mae_inr": float(mae),
    "rmse_inr": float(rmse),
    "test_samples": int(len(y_test)),
    "dataset": "CarDekho - Car details v3.csv",
    "test_fraction": 0.2,
}

metrics_path = model_dir / "model_metrics.json"
with metrics_path.open("w", encoding="utf-8") as file:
    json.dump(metrics, file, ensure_ascii=False, indent=2)

model_path = model_dir / "car_pred_pipeline.joblib"
# File lưu bộ tiền xử lý và mô hình, còn các cột đặc trưng được tạo ở trên.
joblib.dump(pipeline, model_path)

print(f"Đã lưu Pipeline tại {model_path}")