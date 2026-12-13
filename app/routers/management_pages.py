from pathlib import Path

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from jwt.exceptions import InvalidTokenError
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.security import decode_token
from app.db.session import get_db
from app.models.car import Car
from app.models.customer import Customer
from app.models.sale import Sale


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
