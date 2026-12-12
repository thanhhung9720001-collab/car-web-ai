from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.services import car_service
from app.schemas.car import CarCreate, CarStockUpdate
from app.routers.deps import get_current_user

router = APIRouter(
    prefix="/cars",
    tags=["cars"],
    dependencies=[Depends(get_current_user)],
)

# Route lấy danh sách tất cả các xe có phân trang
@router.get("")
def get_all_cars(
    skip: int = Query(default=1, ge=1),
    limit: int = Query(default=20, ge=1),
    db: Session = Depends(get_db),
):
    return car_service.list_cars(db, skip=skip, limit=limit)

# Route lấy danh sách các xe theo tên thương hiệu có phân trang
@router.get("/brand/{name}")
def get_cars_by_brand(
    name: str,
    skip: int = Query(default=1, ge=1),
    limit: int = Query(default=20, ge=1),
    db: Session = Depends(get_db),
):
    car = car_service.list_cars_by_brand(db, name=name, skip=skip, limit=limit)
    if not car:
        raise HTTPException(status_code=404, detail="Car not found")
    return car

# Route lấy danh sách các xe theo khoảng giá có phân trang
@router.get("/price-range")
def get_cars_by_price_range(
    min_price: int,
    max_price: int,
    skip: int = Query(default=1, ge=1),
    limit: int = Query(default=20, ge=1),
    db: Session = Depends(get_db),
):
    if min_price > max_price:
        raise HTTPException(
            status_code=400, detail="min_price must be less than or equal to max_price"
        )
    cars = car_service.list_cars_by_price_range(
        db, min_price=min_price, max_price=max_price, skip=skip, limit=limit
    )
    if not cars:
        raise HTTPException(status_code=404, detail="Car not found")
    return cars

# Route lấy danh sách các xe theo năm sản xuất có phân trang
@router.get("/year")
def get_cars_by_year(
    min_year: int,
    max_year: int,
    skip: int = Query(default=1, ge=1),
    limit: int = Query(default=20, ge=1),
    db: Session = Depends(get_db),
):
    if min_year > max_year:
        raise HTTPException(
            status_code=400, detail="min_year must be less than or equal to max_year"
        )
    cars = car_service.list_cars_by_year(db, min_year=min_year, max_year=max_year, skip=skip, limit=limit)
    if not cars:
        raise HTTPException(status_code=404, detail="Car not found")
    return cars

# Route lấy danh sách các xe theo loại nhiên liệu có phân trang
@router.get("/fuel-type/{fuel_type}")
def get_cars_by_fuel_type(
    fuel_type: str,
    skip: int = Query(default=1, ge=1),
    limit: int = Query(default=20, ge=1),
    db: Session = Depends(get_db),
):
    cars = car_service.list_car_by_fuel_type(db, fuel_type=fuel_type, skip=skip, limit=limit)
    if not cars:
        raise HTTPException(status_code=404, detail="Car not found")
    return cars

# Route lấy danh sách các xe theo loại truyền động có phân trang
@router.get("/transmission/{transmission_type}")
def get_cars_by_transmission(
    transmission_type: str,
    skip: int = Query(default=1, ge=1),
    limit: int = Query(default=20, ge=1),
    db: Session = Depends(get_db),
):
    cars = car_service.list_car_by_transmission(db, transmission=transmission_type, skip=skip, limit=limit)
    if not cars:
        raise HTTPException(status_code=404, detail="Car not found")
    return cars

# Route lấy danh sách các xe theo số km đã đi có phân trang
@router.get("/km-driven")
def get_cars_by_km_driven(
    min_km: int,
    max_km: int,
    skip: int = Query(default=1, ge=1),
    limit: int = Query(default=20, ge=1),
    db: Session = Depends(get_db),
):
    if min_km > max_km:
        raise HTTPException(
            status_code=400, detail="min_km must be less than or equal to max_km"
        )
    cars = car_service.list_car_by_km_driven(db, min_km=min_km, max_km=max_km, skip=skip, limit=limit)
    if not cars:
        raise HTTPException(status_code=404, detail="Car not found")
    return cars

# Route lấy danh sách các xe theo số ghế có phân trang
@router.get("/seats")
def get_cars_by_seats(
    min_seats: int,
    max_seats: int,
    skip: int = Query(default=1, ge=1),
    limit: int = Query(default=20, ge=1),
    db: Session = Depends(get_db),
):
    if min_seats > max_seats:
        raise HTTPException(
            status_code=400, detail="min_seats must be less than or equal to max_seats"
        )
    cars = car_service.list_car_by_seats(db, min_seats=min_seats, max_seats=max_seats, skip=skip, limit=limit)
    if not cars:
        raise HTTPException(status_code=404, detail="Car not found")
    return cars

# Route lấy danh sách các xe theo loại chủ sở hữu có phân trang
@router.get("/owner-type/{owner_type}")
def get_cars_by_owner_type(
    owner_type: str,
    skip: int = Query(default=1, ge=1),
    limit: int = Query(default=20, ge=1),
    db: Session = Depends(get_db),
):
    cars = car_service.list_car_by_owner_type(db, owner_type=owner_type, skip=skip, limit=limit)
    if not cars:
        raise HTTPException(status_code=404, detail="Car not found")
    return cars

# Route lấy danh sách các xe theo loại người bán có phân trang
@router.get("/seller-type/{seller_type}")
def get_cars_by_seller_type(
    seller_type: str,
    skip: int = Query(default=1, ge=1),
    limit: int = Query(default=20, ge=1),
    db: Session = Depends(get_db),
):
    cars = car_service.list_car_by_seller_type(db, seller_type=seller_type, skip=skip, limit=limit)
    if not cars:
        raise HTTPException(status_code=404, detail="Car not found")
    return cars

#Route thống kê giá bán theo năm sản xuất
@router.get("/price-stats/{year}")
def get_price_stats_by_year(year: int, db: Session = Depends(get_db)):
    stats = car_service.get_price_stats_by_year(db, year)
    if not stats:
        raise HTTPException(status_code=404, detail="No cars found for the specified year")
    return stats

# Route lấy thông tin chi tiết của một xe theo id
# Đặt sau các route tĩnh như /year để FastAPI nhận đúng đường dẫn.
@router.get("/{car_id}")
def get_car_by_id(car_id: int, db: Session = Depends(get_db)):
    car = car_service.get_car_by_id(db, car_id)
    if not car:
        raise HTTPException(status_code=404, detail="Car not found")
    return car

# Route thêm một xe mới vào cơ sở dữ liệu
@router.post("", status_code=201)
def create_car(data: CarCreate, db: Session = Depends(get_db)):
    new_car = car_service.create_car(db, data)
    return new_car

# Route update thông tin một xe theo id
@router.put("/{car_id}")
def update_car(car_id: int, data: CarCreate, db: Session = Depends(get_db)):
    updated_car = car_service.update_car(db, car_id, data)
    if not updated_car:
        raise HTTPException(status_code=404, detail="Car not found")
    return updated_car

# Route cập nhật một phần thông tin kho của xe.
@router.patch("/{car_id}/stock")
def update_car_stock(car_id: int, data: CarStockUpdate, db: Session = Depends(get_db)):
    try:
        car = car_service.update_car_stock(db, car_id, data)
    except ValueError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error

    if car is None:
        raise HTTPException(status_code=404, detail="Car not found")
    return car


# Route xóa một xe theo id
@router.delete("/{car_id}", status_code=204)
def delete_car(car_id: int, db: Session = Depends(get_db)):
    success = car_service.delete_car(db, car_id)
    if not success:
        raise HTTPException(status_code=404, detail="Car not found")
    return Response(status_code=204)
