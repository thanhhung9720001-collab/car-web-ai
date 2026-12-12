from datetime import date
from pathlib import Path

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from jwt.exceptions import InvalidTokenError
from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.security import decode_token
from app.db.session import get_db
from app.models.car import Car
from app.models.customer import Customer
from app.models.sale import Sale
from app.schemas.customer import CustomerInput
from app.schemas.sale import SaleInput
from app.services import customer_service, sales_service
from app.services.currency_service import format_vnd, inr_to_vnd, vnd_to_inr


router = APIRouter()
templates = Jinja2Templates(directory=Path(__file__).resolve().parents[2] / "templates")


def login_redirect(request: Request):
    token = request.cookies.get("access_token")
    if not token:
        return RedirectResponse(url="/login", status_code=303)
    try:
        decode_token(token)
    except InvalidTokenError:
        return RedirectResponse(url="/login", status_code=303)
    return None


def customer_form_context(customer=None, error: str | None = None, form_data: dict | None = None):
    return {"customer": customer, "error": error, "form_data": form_data or {}}


def customer_validation_message(error: ValidationError) -> str:
    first_error = error.errors()[0]
    field = first_error.get("loc", ("",))[0]
    error_type = first_error.get("type")
    messages = {
        ("full_name", "string_too_long"): "Họ và tên không được vượt quá 200 ký tự.",
        ("full_name", "string_too_short"): "Vui lòng nhập họ tên từ 2 ký tự trở lên.",
        ("full_name", "value_error"): "Vui lòng nhập họ tên từ 2 ký tự trở lên.",
        ("phone", "string_too_long"): "Số điện thoại không được vượt quá 30 ký tự.",
        ("phone", "string_too_short"): "Vui lòng nhập số điện thoại có ít nhất 8 ký tự.",
        ("phone", "value_error"): "Vui lòng nhập số điện thoại có ít nhất 8 ký tự.",
        ("email", "string_too_long"): "Email không được vượt quá 254 ký tự.",
        ("email", "value_error"): "Email chưa đúng định dạng.",
        ("province", "string_too_long"): "Tên tỉnh / thành không được vượt quá 120 ký tự.",
        ("occupation", "string_too_long"): "Nghề nghiệp không được vượt quá 120 ký tự.",
        ("monthly_income_range", "string_too_long"): "Khoảng thu nhập không được vượt quá 80 ký tự.",
    }
    return messages.get((field, error_type), "Vui lòng kiểm tra lại thông tin khách hàng.")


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


@router.get("/management", response_class=HTMLResponse)
def management_home(request: Request, db: Session = Depends(get_db)):
    redirect = login_redirect(request)
    if redirect:
        return redirect

    stats = {
        # cars also contains the imported CarDekho training dataset. Only rows
        # with a stock status belong to the store inventory shown in /inventory.
        "cars": db.scalar(
            select(func.count())
            .select_from(Car)
            .where(Car.stock_status.in_(["available", "reserved", "sold"]))
        ) or 0,
        "customers": db.scalar(select(func.count()).select_from(Customer)) or 0,
        "sales": db.scalar(select(func.count()).select_from(Sale)) or 0,
    }
    return templates.TemplateResponse(
        request=request,
        name="management.html",
        context={"stats": stats},
    )


@router.get("/customers", response_class=HTMLResponse)
def customers_page(
    request: Request,
    q: str = Query(default="", max_length=100),
    page: int = Query(default=1, ge=1),
    db: Session = Depends(get_db),
):
    redirect = login_redirect(request)
    if redirect:
        return redirect
    q = q.strip()
    customers, total = customer_service.list_customers(db, q, page)
    return templates.TemplateResponse(
        request=request,
        name="customers.html",
        context={
            "customers": customers,
            "q": q,
            "page": page,
            "page_size": 20,
            "has_next": page * 20 < total,
            "total": total,
        },
    )


@router.get("/customers/new", response_class=HTMLResponse)
def new_customer_page(request: Request):
    redirect = login_redirect(request)
    if redirect:
        return redirect
    return templates.TemplateResponse(
        request=request,
        name="customer_form.html",
        context=customer_form_context(),
    )


@router.post("/customers/new", response_class=HTMLResponse)
async def create_customer_page(request: Request, db: Session = Depends(get_db)):
    redirect = login_redirect(request)
    if redirect:
        return redirect
    form_data = dict(await request.form())
    try:
        customer_data = CustomerInput.model_validate(form_data)
    except ValidationError as error:
        return templates.TemplateResponse(
            request=request,
            name="customer_form.html",
            context=customer_form_context(error=customer_validation_message(error), form_data=form_data),
            status_code=422,
        )
    customer = customer_service.create_customer(db, customer_data)
    return RedirectResponse(url=f"/customers/{customer.id}", status_code=303)


@router.get("/customers/{customer_id}/edit", response_class=HTMLResponse)
def edit_customer_page(customer_id: int, request: Request, db: Session = Depends(get_db)):
    redirect = login_redirect(request)
    if redirect:
        return redirect
    customer = customer_service.get_customer(db, customer_id)
    if customer is None:
        return RedirectResponse(url="/customers", status_code=303)
    return templates.TemplateResponse(
        request=request,
        name="customer_form.html",
        context=customer_form_context(customer=customer),
    )


@router.post("/customers/{customer_id}/edit", response_class=HTMLResponse)
async def update_customer_page(customer_id: int, request: Request, db: Session = Depends(get_db)):
    redirect = login_redirect(request)
    if redirect:
        return redirect
    customer = customer_service.get_customer(db, customer_id)
    if customer is None:
        return RedirectResponse(url="/customers", status_code=303)
    form_data = dict(await request.form())
    try:
        customer_data = CustomerInput.model_validate(form_data)
    except ValidationError as error:
        return templates.TemplateResponse(
            request=request,
            name="customer_form.html",
            context=customer_form_context(
                customer=customer,
                error=customer_validation_message(error),
                form_data=form_data,
            ),
            status_code=422,
        )
    customer_service.update_customer(db, customer, customer_data)
    return RedirectResponse(url=f"/customers/{customer.id}", status_code=303)


@router.get("/customers/{customer_id}", response_class=HTMLResponse)
def customer_detail_page(customer_id: int, request: Request, db: Session = Depends(get_db)):
    redirect = login_redirect(request)
    if redirect:
        return redirect
    customer = customer_service.get_customer(db, customer_id)
    if customer is None:
        return RedirectResponse(url="/customers", status_code=303)
    sales = sales_service.list_customer_sales(db, customer_id)
    return templates.TemplateResponse(
        request=request,
        name="customer_detail.html",
        context={
            "customer": customer,
            "sales": sales,
            "format_vnd": format_vnd,
            "gross_profit": sales_service.gross_profit,
        },
    )


@router.post("/customers/{customer_id}/delete")
def delete_customer_page(customer_id: int, request: Request, db: Session = Depends(get_db)):
    redirect = login_redirect(request)
    if redirect:
        return redirect
    customer = customer_service.get_customer(db, customer_id)
    if customer is None:
        return RedirectResponse(url="/customers", status_code=303)
    try:
        customer_service.delete_customer(db, customer)
    except IntegrityError:
        db.rollback()
        return RedirectResponse(url=f"/customers/{customer_id}?error=has_sales", status_code=303)
    return RedirectResponse(url="/customers", status_code=303)


@router.get("/sales", response_class=HTMLResponse)
def sales_page(
    request: Request,
    page: int = Query(default=1, ge=1),
    db: Session = Depends(get_db),
):
    redirect = login_redirect(request)
    if redirect:
        return redirect
    sales, total = sales_service.list_sales(db, page)
    return templates.TemplateResponse(
        request=request,
        name="sales.html",
        context={
            "sales": sales,
            "page": page,
            "has_next": page * 20 < total,
            "total": total,
            "format_vnd": format_vnd,
            "gross_profit": sales_service.gross_profit,
        },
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
    try:
        submitted = SaleInput.model_validate(form_data)
        stored_data = submitted.model_dump()
        for field in ("sale_price", "cost_price", "direct_cost"):
            stored_data[field] = vnd_to_inr(stored_data[field])
        sale_data = SaleInput.model_validate(stored_data)
        sales_service.create_sale(db, sale_data)
    except ValidationError as error:
        return templates.TemplateResponse(
            request=request,
            name="sale_form.html",
            context=sale_form_context(db, error=str(error), form_data=form_data),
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
