from pathlib import Path
from decimal import Decimal
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from jwt.exceptions import InvalidTokenError
from sqlalchemy.orm import Session
from pydantic import ValidationError
from starlette.datastructures import FormData
from sqlalchemy.exc import IntegrityError

from app.core.security import decode_token
from app.db.session import get_db
from app.services import car_service
from app.schemas.car import CarStockUpdate, InventoryCarCreate
from app.services.currency_service import format_vnd, inr_to_vnd, vnd_to_inr


router = APIRouter()
templates = Jinja2Templates(
    directory=Path(__file__).resolve().parents[2] / "templates"
)

# Hàm login_redirect để kiểm tra token và chuyển hướng nếu không hợp lệ
def login_redirect(request: Request):
    token = request.cookies.get("access_token")
    if not token:
        return RedirectResponse(url="/login", status_code=303)

    try:
        decode_token(token)
    except InvalidTokenError:
        return RedirectResponse(url="/login", status_code=303)

    return None

# Hàm parse_inventory_filters để kiểm tra và chuyển đổi các tham số lọc từ chuỗi sang số nguyên
def parse_inventory_filters(
    min_price: str,
    max_price: str,
    year: str,
    seats: str,
) -> tuple[int | None, int | None, int | None, int | None]:
    try:
        min_value = int(min_price) if min_price else None
        max_value = int(max_price) if max_price else None
    except ValueError:
        raise HTTPException(status_code=400, detail="Giá phải là số nguyên.")

    if (min_value is not None and min_value < 0) or (
        max_value is not None and max_value < 0
    ):
        raise HTTPException(status_code=400, detail="Giá phải từ 0 trở lên.")

    if min_value is not None and max_value is not None and min_value > max_value:
        raise HTTPException(
            status_code=400,
            detail="Giá từ phải nhỏ hơn hoặc bằng giá đến.",
        )

    try:
        year_value = int(year) if year else None
    except ValueError:
        raise HTTPException(
            status_code=400,
            detail="Năm sản xuất phải là số nguyên.",
        )

    if year_value is not None and year_value < 1:
        raise HTTPException(
            status_code=400,
            detail="Năm sản xuất phải lớn hơn 0.",
        )

    try:
        seats_value = int(seats) if seats else None
    except ValueError:
        raise HTTPException(
            status_code=400,
            detail="Số ghế phải là số nguyên.",
        )

    if seats_value is not None and seats_value < 1:
        raise HTTPException(
            status_code=400,
            detail="Số ghế phải lớn hơn 0.",
        )

    # Filter fields are entered in VND while the database stores INR.
    min_value = vnd_to_inr(min_value) if min_value is not None else None
    max_value = vnd_to_inr(max_value) if max_value is not None else None
    return min_value, max_value, year_value, seats_value

# Tạo route mở trang inventory
@router.get("/inventory", response_class=HTMLResponse)
def inventory_page(
    request: Request,
    db: Session = Depends(get_db),
    brand: str = "",
    status: str = "",
    fuel: str = "",
    min_price: str = "",
    max_price: str = "",
    page: int = Query(default=1, ge=1),
    year: str = "",
    seats: str = "",
):
    redirect = login_redirect(request)
    if redirect:
        return redirect

    min_value, max_value, year_value, seats_value = parse_inventory_filters(
        min_price,
        max_price,
        year,
        seats,
    )

    page_size = 20
    brand = brand.strip()
    cars = car_service.list_inventory_cars(
        db,
        brand,
        status,
        fuel,
        page,
        page_size,
        min_price=min_value,
        max_price=max_value,
        year=year_value,
        seats=seats_value,
    )

    statuses = {
        "available": "Có sẵn",
        "reserved": "Đã giữ chỗ",
        "sold": "Đã bán",
    }
    fuel_options = {
        "petrol": "Xăng",
        "diesel": "Dầu diesel",
        "electric": "Điện",
        "hybrid": "Hybrid",
        "cng": "CNG",
        "lpg": "LPG",
    }

    return templates.TemplateResponse(
        request=request,
        name="inventory.html",
        context={
            "cars": cars[:page_size],
            "brand": brand,
            "status": status,
            "statuses": statuses,
            "fuel": fuel,
            "fuel_options": fuel_options,
            "page": page,
            "has_next": len(cars) > page_size,
            "min_price": min_price,
            "max_price": max_price,
            "year": year,
            "seats": seats,
            "format_vnd": format_vnd,
        },
    )


@router.get("/inventory/new", response_class=HTMLResponse)
def new_inventory_car_page(request: Request):
    redirect = login_redirect(request)
    if redirect:
        return redirect
    return templates.TemplateResponse(
        request=request,
        name="car_new.html",
        context={"today": date.today().isoformat(), "form_data": {}},
    )


@router.post("/inventory/new", response_class=HTMLResponse)
async def create_inventory_car_page(request: Request, db: Session = Depends(get_db)):
    redirect = login_redirect(request)
    if redirect:
        return redirect
    form_data = dict(await request.form())
    for field in (
        "selling_price", "fuel", "seller_type", "transmission", "owner",
        "mileage", "engine", "max_power", "torque", "seats", "listed_on",
    ):
        if form_data.get(field) == "":
            form_data[field] = None
    try:
        submitted = InventoryCarCreate.model_validate(form_data)
    except ValidationError as error:
        return templates.TemplateResponse(
            request=request,
            name="car_new.html",
            context={"today": date.today().isoformat(), "form_data": form_data, "error": str(error)},
            status_code=422,
        )

    values = submitted.model_dump()
    values["purchase_price"] = vnd_to_inr(values["purchase_price"])
    values["asking_price"] = vnd_to_inr(values["asking_price"])
    car = car_service.create_inventory_car(db, InventoryCarCreate.model_validate(values))
    return RedirectResponse(url=f"/inventory/{car.id}/edit", status_code=303)

# Hàm build_stock_update để tạo một đối tượng CarStockUpdate từ dữ liệu form
def build_stock_update(form_data: FormData) -> CarStockUpdate:
    fields = ("stocked_on", "purchase_price", "listed_on", "asking_price")
    values = {field: form_data.get(field) or None for field in fields}

    for field in ("purchase_price", "asking_price"):
        if values[field] is not None:
            try:
                values[field] = vnd_to_inr(Decimal(values[field]))
            except (ValueError, TypeError):
                pass  # Let the schema return its standard validation error.

    if "stock_status" in form_data:
        values["stock_status"] = form_data.get("stock_status")

    try:
        return CarStockUpdate.model_validate(values)
    except ValidationError as error:
        raise HTTPException(status_code=422, detail=error.errors()) from error

# Tạo route mở trang sửa
@router.get("/inventory/{car_id}/edit", response_class=HTMLResponse)
def edit_inventory_page(
    car_id: int,
    request: Request,
    db: Session = Depends(get_db),
):
    redirect = login_redirect(request)
    if redirect:
        return redirect

    car = car_service.get_car_by_id(db, car_id)
    if car is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy xe.")

    return templates.TemplateResponse(
        request=request,
        name="car_edit.html",
        context={"car": car, "format_vnd": format_vnd, "inr_to_vnd": inr_to_vnd},
    )

# Tạo route xử lý lưu thông tin sửa
@router.post("/inventory/{car_id}/edit")
async def save_inventory_edit(
    car_id: int,
    request: Request,
    db: Session = Depends(get_db),
):
    redirect = login_redirect(request)
    if redirect:
        return redirect

    if car_service.get_car_by_id(db, car_id) is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy xe.")

    data = build_stock_update(await request.form())

    try:
        car_service.update_car_stock(db, car_id, data)
    except ValueError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error

    return RedirectResponse(url="/inventory", status_code=303)

# Tạo route xử lý xóa xe
@router.post("/inventory/{car_id}/delete")
def delete_inventory_car(
    car_id: int,
    request: Request,
    db: Session = Depends(get_db),
):
    redirect = login_redirect(request)
    if redirect:
        return redirect

    try:
        deleted = car_service.delete_car(db, car_id)
    except IntegrityError as error:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Không thể xóa xe vì đã có dữ liệu giao dịch liên quan.",
        ) from error

    if not deleted:
        raise HTTPException(status_code=404, detail="Không tìm thấy xe.")

    return RedirectResponse(url="/inventory", status_code=303)
