from datetime import date
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.models.car import Car
from app.models.customer import Customer
from app.models.sale import Sale
from app.schemas.sale import SaleInput


def list_sales(db: Session, page: int = 1, page_size: int = 20):
    statement = select(Sale).options(joinedload(Sale.customer), joinedload(Sale.car))
    total = db.scalar(select(func.count()).select_from(Sale)) or 0
    sales = list(
        db.scalars(
            statement.order_by(Sale.sold_on.desc(), Sale.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    )
    return sales, total


def list_customer_sales(db: Session, customer_id: int) -> list[Sale]:
    return list(
        db.scalars(
            select(Sale)
            .options(joinedload(Sale.car))
            .where(Sale.customer_id == customer_id)
            .order_by(Sale.sold_on.desc(), Sale.id.desc())
        )
    )


def create_sale(db: Session, data: SaleInput) -> Sale:
    car = db.get(Car, data.car_id, with_for_update=True)
    customer = db.get(Customer, data.customer_id)
    if car is None:
        raise ValueError("Không tìm thấy xe.")
    if customer is None:
        raise ValueError("Không tìm thấy khách hàng.")
    if car.stock_status == "sold":
        raise ValueError("Xe này đã được bán.")
    if car.stock_status not in ("available", "reserved"):
        raise ValueError("Chỉ có thể ghi nhận bán xe đang có sẵn hoặc đã giữ chỗ.")

    sale = Sale(
        customer_id=customer.id,
        car_id=car.id,
        sold_on=data.sold_on,
        sale_price=data.sale_price,
        cost_price=data.cost_price,
        direct_cost=data.direct_cost,
    )
    car.stock_status = "sold"
    car.updated_at = func.now()
    db.add(sale)
    try:
        db.commit()
        db.refresh(sale)
        return sale
    except IntegrityError as error:
        db.rollback()
        raise ValueError("Xe này đã có giao dịch bán được ghi nhận.") from error


def gross_profit(sale: Sale) -> Decimal:
    return Decimal(sale.sale_price) - Decimal(sale.cost_price) - Decimal(sale.direct_cost or 0)
