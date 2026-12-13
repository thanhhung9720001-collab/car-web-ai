from fastapi import FastAPI
from app.routers import auth, auth_pages, car, inventory_pages, ai_pages, management_pages, customer_page, sale_page, dashboard_pages
from pathlib import Path
from fastapi.staticfiles import StaticFiles
from contextlib import asynccontextmanager
from app.services.ai_service import load_model
from app.db.session import engine
from app.models.base import Base
from app.models import customer, prediction_history, sale, assistant_chat
from fastapi.responses import JSONResponse

@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    if (Path(__file__).resolve().parent / "model_AI" / "car_pred_pipeline.joblib").is_file():
        load_model()
    yield

app = FastAPI(title="Car Price Prediction API", version="1.0.0", lifespan=lifespan)

base_dir = Path(__file__).resolve().parent

@app.get("/health")
def health_check():
    return JSONResponse({"status": "ok"})

# Tên static được dùng trong url_for() để tạo đường dẫn tới CSS.
app.mount(
    "/static",
    StaticFiles(directory=base_dir / "static"),
    name="static",
)

app.include_router(car.router)
app.include_router(auth.router)
app.include_router(auth_pages.router)
app.include_router(inventory_pages.router)
app.include_router(ai_pages.router)
app.include_router(management_pages.router)
app.include_router(customer_page.router)
app.include_router(sale_page.router)
app.include_router(dashboard_pages.router)
