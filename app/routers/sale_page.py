from datetime import date
from decimal import Decimal

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.car import Car
from app.models.customer import Customer
from app.routers.management_pages import login_redirect, templates
from app.schemas.sale import SaleInput
from app.services import sales_service
from app.services.currency_service import format_vnd, inr_to_vnd, vnd_to_inr


router = APIRouter()


def sale_form_context(db: Session, error: str | None = None, form_data: dict | None = None):
    customers = list(db.scalars(select(Customer).order_by(Customer.full_name, Customer.id)))
    cars = list(
        db.scalars(
            select(Car)
            .where(Car.stock_status.in_(["available", "reserved"]))
            .order_by(Car.name, Car.id)
        )
    )
    return {
        "customers": customers,
        "cars": cars,
        "error": error,
        "form_data": form_data or {},
        "inr_to_vnd": inr_to_vnd,
        "format_vnd": format_vnd,
        "today": date.today().isoformat(),
    }


def sale_validation_message(error: ValidationError) -> str:
    first_error = error.errors()[0]
    field = first_error.get("loc", ("",))[0]
    messages = {
        "customer_id": "Vui lòng chọn khách hàng hợp lệ.",
        "car_id": "Vui lòng chọn xe hợp lệ.",
        "sold_on": "Ngày bán không hợp lệ.",
        "sale_price": "Giá chốt phải lớn hơn 0.",
        "cost_price": "Giá vốn phải lớn hơn hoặc bằng 0.",
        "direct_cost": "Chi phí trực tiếp phải lớn hơn hoặc bằng 0.",
    }
    return messages.get(field, "Vui lòng kiểm tra lại thông tin giao dịch.")


def parse_sales_filters(
    from_date: str,
    to_date: str,
    min_price: str,
    max_price: str,
) -> tuple[date | None, date | None, Decimal | None, Decimal | None]:
    try:
        parsed_from = date.fromisoformat(from_date) if from_date else None
        parsed_to = date.fromisoformat(to_date) if to_date else None
    except ValueError as error:
        raise ValueError("Khoảng ngày bán không hợp lệ.") from error

    if parsed_from is not None and parsed_to is not None and parsed_from > parsed_to:
        raise ValueError("Ngày bắt đầu phải trước hoặc bằng ngày kết thúc.")

    try:
        min_vnd = int(min_price) if min_price else None
        max_vnd = int(max_price) if max_price else None
    except ValueError as error:
        raise ValueError("Giá chốt phải là số nguyên.") from error

    if (min_vnd is not None and min_vnd < 0) or (max_vnd is not None and max_vnd < 0):
        raise ValueError("Giá chốt phải từ 0 trở lên.")

    if min_vnd is not None and max_vnd is not None and min_vnd > max_vnd:
        raise ValueError("Giá chốt từ phải nhỏ hơn hoặc bằng giá đến.")

    return (
        parsed_from,
        parsed_to,
        vnd_to_inr(min_vnd) if min_vnd is not None else None,
        vnd_to_inr(max_vnd) if max_vnd is not None else None,
    )


@router.get("/sales", response_class=HTMLResponse)
def sales_page(
    request: Request,
    q: str = Query(default="", max_length=100),
    from_date: str = Query(default=""),
    to_date: str = Query(default=""),
    min_price: str = Query(default=""),
    max_price: str = Query(default=""),
    page: int = Query(default=1, ge=1),
    db: Session = Depends(get_db),
):
    redirect = login_redirect(request)
    if redirect:
        return redirect

    q = q.strip()
    from_date = from_date.strip()
    to_date = to_date.strip()
    min_price = min_price.strip()
    max_price = max_price.strip()
    has_filters = bool(q or from_date or to_date or min_price or max_price)

    error_message: str | None = None
    try:
        parsed_from, parsed_to, min_inr, max_inr = parse_sales_filters(
            from_date, to_date, min_price, max_price
        )
        sales, total = sales_service.list_sales(
            db,
            query=q,
            from_date=parsed_from,
            to_date=parsed_to,
            min_price=min_inr,
            max_price=max_inr,
            page=page,
        )
        status_code = 200
    except ValueError as error:
        error_message = str(error)
        sales, total = [], 0
        status_code = 422

    return templates.TemplateResponse(
        request=request,
        name="sales.html",
        context={
            "sales": sales,
            "q": q,
            "from_date": from_date,
            "to_date": to_date,
            "min_price": min_price,
            "max_price": max_price,
            "has_filters": has_filters,
            "error": error_message,
            "page": page,
            "has_next": page * 20 < total,
            "total": total,
            "format_vnd": format_vnd,
            "gross_profit": sales_service.gross_profit,
        },
        status_code=status_code,
    )


@router.get("/sales/new", response_class=HTMLResponse)
def new_sale_page(
    request: Request,
    customer_id: int | None = None,
    car_id: int | None = None,
    db: Session = Depends(get_db),
):
    redirect = login_redirect(request)
    if redirect:
        return redirect
    return templates.TemplateResponse(
        request=request,
        name="sale_form.html",
        context=sale_form_context(
            db,
            form_data={
                "customer_id": str(customer_id) if customer_id else "",
                "car_id": str(car_id) if car_id else "",
            },
        ),
    )


@router.post("/sales/new", response_class=HTMLResponse)
async def create_sale_page(request: Request, db: Session = Depends(get_db)):
    redirect = login_redirect(request)
    if redirect:
        return redirect
    form_data = dict(await request.form())
    if form_data.get("direct_cost") == "":
        form_data["direct_cost"] = "0"

    try:
        submitted = SaleInput.model_validate(form_data)
        stored_data = submitted.model_dump()
        for field in ("sale_price", "cost_price", "direct_cost"):
            stored_data[field] = vnd_to_inr(stored_data[field])
        if stored_data["sale_price"] <= 0:
            raise ValueError("Giá chốt quá nhỏ sau khi quy đổi sang INR.")
        sale_data = SaleInput.model_validate(stored_data)
        sales_service.create_sale(db, sale_data)
    except ValidationError as error:
        return templates.TemplateResponse(
            request=request,
            name="sale_form.html",
            context=sale_form_context(
                db,
                error=sale_validation_message(error),
                form_data=form_data,
            ),
            status_code=422,
        )
    except ValueError as error:
        return templates.TemplateResponse(
            request=request,
            name="sale_form.html",
            context=sale_form_context(db, error=str(error), form_data=form_data),
            status_code=409,
        )
    return RedirectResponse(url="/sales", status_code=303)
