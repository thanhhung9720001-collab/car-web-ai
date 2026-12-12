from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.models.customer import Customer
from app.schemas.customer import CustomerInput


def list_customers(db: Session, query: str = "", page: int = 1, page_size: int = 20):
    statement = select(Customer)
    if query:
        pattern = f"%{query.strip()}%"
        statement = statement.where(
            or_(
                Customer.full_name.ilike(pattern),
                Customer.phone.ilike(pattern),
                Customer.email.ilike(pattern),
            )
        )

    total = db.scalar(select(func.count()).select_from(statement.subquery())) or 0
    customers = list(
        db.scalars(
            statement.order_by(Customer.full_name, Customer.id)
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    )
    return customers, total


def get_customer(db: Session, customer_id: int) -> Customer | None:
    return db.get(Customer, customer_id)


def create_customer(db: Session, data: CustomerInput) -> Customer:
    customer = Customer(**data.model_dump())
    db.add(customer)
    db.commit()
    db.refresh(customer)
    return customer


def update_customer(db: Session, customer: Customer, data: CustomerInput) -> Customer:
    for field, value in data.model_dump().items():
        setattr(customer, field, value)
    customer.updated_at = func.now()
    db.commit()
    db.refresh(customer)
    return customer


def delete_customer(db: Session, customer: Customer) -> None:
    db.delete(customer)
    db.commit()
