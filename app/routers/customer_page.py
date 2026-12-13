from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.routers.management_pages import login_redirect, templates
from app.schemas.customer import CustomerInput
from app.services import customer_service, sales_service
from app.services.currency_service import format_vnd


router = APIRouter()


def customer_form_context(
    customer=None,
    error: str | None = None,
    form_data: dict | None = None,
):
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
            context=customer_form_context(
                error=customer_validation_message(error),
                form_data=form_data,
            ),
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
