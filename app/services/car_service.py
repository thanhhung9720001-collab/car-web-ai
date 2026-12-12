from sqlalchemy import func, select
from sqlalchemy.orm import Session
from app.models.car import Car
from app.schemas.car import CarCreate, CarStockUpdate, InventoryCarCreate

# Service lấy danh sách tất cả các xe có phân trang
def list_cars(db: Session, skip: int = 1, limit: int = 20) -> list[Car]:
    return list(
        # skip là vị trí bắt đầu tính từ 1, còn offset là số dòng bỏ qua.
        db.scalars(select(Car).order_by(Car.id).offset(skip - 1).limit(limit))
    )

# Service lấy danh sách tất cả các xe trong kho có phân trang
def list_inventory_cars(
    db: Session, 
    brand: str, 
    status: str, 
    fuel: str,
    page: int, 
    page_size: int,
    min_price: int | None = None,
    max_price: int | None = None,
    year: int | None = None,
    seats: int | None = None
) -> list[Car]:
    stmt = select(Car).where(
        Car.stock_status.in_(["available", "reserved", "sold"])
    )

    if brand:
        stmt = stmt.where(Car.name.ilike(f"%{brand}%"))

    if status:
        stmt = stmt.where(Car.stock_status == status)

    if fuel:
        stmt = stmt.where(Car.fuel.ilike(f"%{fuel}%"))

    if min_price is not None:
        stmt = stmt.where(Car.asking_price >= min_price)

    if max_price is not None:
        stmt = stmt.where(Car.asking_price <= max_price)

    if year is not None:
        stmt = stmt.where(Car.year == year)     

    if seats is not None:
        stmt = stmt.where(Car.seats == seats)
        
    stmt = (
        stmt.order_by(Car.id)
        .offset((page - 1) * page_size)
        .limit(page_size + 1)
    )
    return list(db.scalars(stmt))

# Service lấy danh sách xe theo id
def get_car_by_id(db: Session, car_id: int) -> Car | None:
    return db.get(Car, car_id)

# Service lấy danh sách các xe theo tên thương hiệu có phân trang
def list_cars_by_brand(db: Session, name: str, skip: int = 1, limit: int = 20) -> list[Car]:
    return list(
        db.scalars(
            select(Car)
            # ILIKE tìm theo một phần tên và bỏ qua hoa thường.
            .where(Car.name.ilike(f"%{name}%"))
            .order_by(Car.id)
            .offset(skip - 1)
            .limit(limit)
        )
    )

# Service lấy danh sách các xe theo khoảng giá có phân trang
def list_cars_by_price_range(db: Session, min_price: int, max_price: int, skip: int = 1, limit: int = 20) -> list[Car]:
    return list(
        db.scalars(
            select(Car)
            .where(Car.selling_price.between(min_price, max_price))
            .order_by(Car.id)
            .offset(skip - 1)
            .limit(limit)
        )
    )

# Service lấy danh sách các xe theo năm sản xuất có phân trang
def list_cars_by_year(db: Session, min_year: int, max_year: int, skip: int = 1, limit: int = 20) -> list[Car]:
    return list(
        db.scalars(
            select(Car)
            .where(Car.year >= min_year, Car.year <= max_year)
            .order_by(Car.id)
            .offset(skip - 1)
            .limit(limit)
        )
    )

# Service lấy danh sách các xe theo loại nhiên liệu có phân trang
def list_car_by_fuel_type(db: Session, fuel_type: str, skip: int = 1, limit: int = 20) -> list[Car]:
    return list(
        db.scalars(
            select(Car)
            .where(Car.fuel.ilike(f"%{fuel_type}%"))
            .order_by(Car.id)
            .offset(skip - 1)
            .limit(limit)
        )
    )

# Service lấy danh sách các xe theo loại truyền động có phân trang
def list_car_by_transmission(db: Session, transmission: str, skip: int =
    1, limit: int = 20) -> list[Car]:
        return list(
            db.scalars(
                select(Car)
                .where(Car.transmission.ilike(f"%{transmission}%"))
                .order_by(Car.id)
                .offset(skip - 1)
                .limit(limit)
            )
        )

# Service lấy danh sách các xe theo số km đã đi có phân trang
def list_car_by_km_driven(db: Session, min_km: int, max_km: int, skip: int = 1, limit: int = 20) -> list[Car]:
    return list(
        db.scalars(
            select(Car)
            .where(Car.km_driven.between(min_km, max_km))
            .order_by(Car.id)
            .offset(skip - 1)
            .limit(limit)
        )
    )

# Service lấy danh sách các xe theo số ghế có phân trang
def list_car_by_seats(db: Session, min_seats: int, max_seats: int, skip: int = 1, limit: int = 20) -> list[Car]:
    return list(
        db.scalars(
            select(Car)
            .where(Car.seats.between(min_seats, max_seats))
            .order_by(Car.id)
            .offset(skip - 1)
            .limit(limit)
        )
    )

# Service lấy danh sách các xe theo loại chủ sở hữu có phân trang
def list_car_by_owner_type(db: Session, owner_type: str, skip: int = 1, limit: int = 20) -> list[Car]:
    return list(
        db.scalars(
            select(Car)
            .where(Car.owner.ilike(f"%{owner_type}%"))
            .order_by(Car.id)
            .offset(skip - 1)
            .limit(limit)
        )
    )

# Service lấy danh sách các xe theo loại người bán có phân trang
def list_car_by_seller_type(db: Session, seller_type: str, skip: int = 1, limit: int = 20) -> list[Car]:
    return list(
        db.scalars(
            select(Car)
            .where(Car.seller_type.ilike(f"%{seller_type}%"))
            .order_by(Car.id)
            .offset(skip - 1)
            .limit(limit)
        )
    )

# Service thống kê giá bán theo năm sản xuất
def get_price_stats_by_year(db: Session, year: int) -> dict | None:
    result = db.execute(
        select(
            func.min(Car.selling_price),
            func.max(Car.selling_price),
            func.avg(Car.selling_price),
            func.count(Car.id)
        ).where(Car.year == year)
    ).one()
    # Truy vấn tổng hợp vẫn trả một hàng khi số xe bằng 0.
    if result[3] == 0:
        return None
    return {
        "year": year,
        "min_price": result[0],
        "max_price": result[1],
        "avg_price": result[2],
    }

# Service thêm một xe mới vào cơ sở dữ liệu
def create_car(db: Session, data:CarCreate) -> Car:
    new_car = Car(**data.model_dump())
    db.add(new_car)
    db.commit()
    db.refresh(new_car)
    return new_car


def create_inventory_car(db: Session, data: InventoryCarCreate) -> Car:
    new_car = Car(**data.model_dump())
    db.add(new_car)
    db.commit()
    db.refresh(new_car)
    return new_car

# Service update thông tin một xe theo id
def update_car(db: Session, car_id: int, data: CarCreate) -> Car | None:
    car = db.get(Car, car_id)
    if not car:
        return None
    # PUT ghi lại toàn bộ trường trong schema, kể cả giá trị None.
    for key, value in data.model_dump().items():
        setattr(car, key, value)
    db.commit()
    db.refresh(car)
    return car

# Service update thông tin kho của một xe theo id
def update_car_stock(db: Session, car_id: int, data: CarStockUpdate) -> Car | None:
    car = db.get(Car, car_id, with_for_update=True)
    if car is None:
        return None

    changes = data.model_dump(exclude_unset=True)
    if not changes:
        return car

    if car.stock_status == "sold" and "stock_status" in changes:
        raise ValueError("Không thể đổi trạng thái kho của xe đã bán.")

    for field, value in changes.items():
        setattr(car, field, value)

    car.updated_at = func.now()
    db.commit()
    db.refresh(car)
    return car

# Service xóa một xe theo id
def delete_car(db: Session, car_id: int) -> bool:
    car = db.get(Car, car_id)
    if not car:
        return False
    db.delete(car)
    db.commit()
    return True
