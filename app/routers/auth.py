from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.user import User
from app.schemas.user import UserCreate, UserRead
from app.services import user_service
from app.core.security import create_access_token
from app.schemas.token import Token
from app.routers.deps import get_current_user

router = APIRouter(prefix="/auth", tags=["auth"])

# Route đăng ký người dùng mới
@router.post("/register", response_model=UserRead, status_code=status.HTTP_201_CREATED)
def register(data: UserCreate, db: Session = Depends(get_db)) -> User:
    existing_user = user_service.get_user_by_email(db, data.email)

    if existing_user is None:
        return user_service.create_user(db, data)

    raise HTTPException(
        status.HTTP_409_CONFLICT,
        "Email đã được đăng ký.",
    )

# Route đăng nhập và lấy token
@router.post("/login", response_model=Token)
def login(
    form: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db),
) -> Token:
    # Swagger gửi email qua trường username của form OAuth2.
    user = user_service.authenticate(db, form.username, form.password)

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Email hoặc mật khẩu không đúng.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return Token(access_token=create_access_token(user.id))

# Route lấy thông tin người dùng hiện tại
@router.get("/me", response_model=UserRead)
def read_current_user(current_user: User = Depends(get_current_user)) -> User:
    return current_user